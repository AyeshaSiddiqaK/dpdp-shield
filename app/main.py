import os
import secrets

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Security,
    Query
)
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session

from app.proxy import process_llm_request

from app.consent.database import Base, engine, get_db

from app.consent.manager import (
    grant_consent,
    has_consent,
    withdraw_consent,
    get_consent_history
)

from app.audit import AuditLog
from app.erasure import erase_user_data

from app.auth import (
    register_user,
    get_authenticated_user,
    rotate_user_key,
    revoke_user_key
)

from app.rate_limit import RateLimitMiddleware
from app.request_limits import RequestSizeLimitMiddleware

from app.retention import (
    configured_audit_retention_days,
    purge_expired_audit_logs
)


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# FASTAPI INITIALIZATION
# --------------------------------------------------

app = FastAPI(
    title="DPDP Shield",
    description="Privacy protection middleware for LLM applications",
    version="1.0.0"
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)


# --------------------------------------------------
# ADMIN AUTHENTICATION
# --------------------------------------------------

admin_api_header = APIKeyHeader(
    name="X-Admin-Key",
    auto_error=False,
    scheme_name="AdminAPIKey"
)


def verify_admin_key(
    api_key: str = Security(admin_api_header)
):
    expected_key = os.getenv("ADMIN_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Admin authentication is not configured."
        )

    if not api_key or not secrets.compare_digest(
        api_key,
        expected_key
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing admin API key."
        )

    return True


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class LLMRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    message: str = Field(
        min_length=1,
        max_length=10000
    )

    purpose: str = Field(
        min_length=2,
        max_length=200
    )


class ConsentRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    purpose: str = Field(
        min_length=2,
        max_length=200
    )

    notice_version: str = Field(
        default="1.0",
        min_length=1,
        max_length=30
    )


class WithdrawRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    purpose: str = Field(
        min_length=2,
        max_length=200
    )


class UserRegistrationRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    user_id: str = Field(
        min_length=1,
        max_length=100
    )


# --------------------------------------------------
# AUDIT LOGGING
# --------------------------------------------------

def create_audit_log(
    db,
    user_id,
    purpose,
    action,
    status,
    pii_detected=0
):
    log = AuditLog(
        user_id=user_id,
        purpose=purpose,
        action=action,
        status=status,
        pii_detected=pii_detected
    )

    db.add(log)
    db.commit()
    db.refresh(log)

    return log


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "DPDP Shield is running",
        "status": "active"
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


# --------------------------------------------------
# USER REGISTRATION
# Admin creates user credentials
# --------------------------------------------------

@app.post("/users/register")
def create_user(
    request: UserRegistrationRequest,
    db: Session = Depends(get_db),
    admin: bool = Security(verify_admin_key)
):
    api_key = register_user(
        db,
        request.user_id
    )

    return {
        "success": True,
        "user_id": request.user_id,
        "api_key": api_key,
        "message": "Save this API key securely. It will not be shown again."
    }


# --------------------------------------------------
# USER API KEY ROTATION
# --------------------------------------------------

@app.post("/users/rotate-key")
def rotate_user_api_key(
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    new_api_key = rotate_user_key(
        db,
        user_id
    )

    return {
        "success": True,
        "user_id": user_id,
        "api_key": new_api_key,
        "message": "API key rotated. Your previous key is now invalid."
    }


# --------------------------------------------------
# ADMIN API KEY REVOCATION
# --------------------------------------------------

@app.delete("/users/{user_id}/key")
def revoke_user_api_key(
    user_id: str,
    db: Session = Depends(get_db),
    admin: bool = Security(verify_admin_key)
):
    revoke_user_key(
        db,
        user_id
    )

    return {
        "success": True,
        "user_id": user_id,
        "message": "User API key revoked."
    }


# --------------------------------------------------
# USER CONSENT MANAGEMENT
# All operations use the authenticated user's identity
# --------------------------------------------------

# GRANT CONSENT

@app.post("/consent/grant")
def create_consent(
    request: ConsentRequest,
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    consent = grant_consent(
        db,
        user_id,
        request.purpose,
        request.notice_version
    )

    return {
        "success": True,
        "message": "Consent recorded",
        "consent_id": consent.id,
        "purpose": consent.purpose,
        "notice_version": consent.notice_version,
        "consent_active": True
    }


# CHECK ACTIVE CONSENT

@app.get("/consent/status")
def consent_status(
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    consents = get_consent_history(
        db,
        user_id
    )

    active_consents = [
        {
            "purpose": consent.purpose,
            "notice_version": consent.notice_version,
            "granted_at": consent.created_at.isoformat()
        }
        for consent in consents
        if consent.granted and consent.withdrawn_at is None
    ]

    return {
        "active_consents": active_consents,
        "count": len(active_consents)
    }


# VIEW CONSENT HISTORY

@app.get("/consent/history")
def consent_history(
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    consents = get_consent_history(
        db,
        user_id
    )

    return [
        {
            "consent_id": consent.id,
            "purpose": consent.purpose,
            "notice_version": consent.notice_version,
            "granted": consent.granted,
            "created_at": consent.created_at.isoformat(),
            "withdrawn_at": (
                consent.withdrawn_at.isoformat()
                if consent.withdrawn_at else None
            )
        }
        for consent in consents
    ]


# WITHDRAW CONSENT

@app.post("/consent/withdraw")
def revoke_consent(
    request: WithdrawRequest,
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    count = withdraw_consent(
        db,
        user_id,
        request.purpose
    )

    return {
        "success": True,
        "withdrawn_records": count,
        "message": (
            "Consent withdrawn"
            if count
            else "No active consent found for this purpose"
        )
    }


# --------------------------------------------------
# PROTECTED LLM CHAT
# --------------------------------------------------

@app.post("/chat")
def chat(
    request: LLMRequest,
    user_id: str = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):

    # Verify purpose-specific consent

    if not has_consent(
        db,
        user_id,
        request.purpose
    ):
        create_audit_log(
            db,
            user_id,
            request.purpose,
            "LLM_REQUEST",
            "BLOCKED"
        )

        raise HTTPException(
            status_code=403,
            detail="Active consent required for this purpose."
        )

    try:

        result = process_llm_request(
            request.message
        )

        create_audit_log(
            db,
            user_id,
            request.purpose,
            "LLM_REQUEST",
            "SUCCESS",
            result.get("pii_detected", 0)
        )

        return result

    except HTTPException as error:

        create_audit_log(
            db,
            user_id,
            request.purpose,
            "LLM_REQUEST",
            "FAILED"
        )

        raise error

    except Exception:

        create_audit_log(
            db,
            user_id,
            request.purpose,
            "LLM_REQUEST",
            "FAILED"
        )

        raise HTTPException(
            status_code=500,
            detail="Internal processing error."
        )


# --------------------------------------------------
# PROTECTED AUDIT LOGS
# Admin only
# --------------------------------------------------

@app.get("/audit/{user_id}")
def get_audit_logs(
    user_id: str,
    db: Session = Depends(get_db),
    admin: bool = Security(verify_admin_key)
):

    logs = (
        db.query(AuditLog)
        .filter(
            AuditLog.user_id == user_id
        )
        .order_by(
            AuditLog.timestamp.desc()
        )
        .all()
    )

    return [
        {
            "id": log.id,
            "user_id": log.user_id,
            "purpose": log.purpose,
            "action": log.action,
            "status": log.status,
            "pii_detected": log.pii_detected,
            "timestamp": log.timestamp.isoformat()
        }
        for log in logs
    ]


# --------------------------------------------------
# PROTECTED RIGHT TO ERASURE
# Admin only
# --------------------------------------------------

@app.delete("/erase/{user_id}")
def erase_user(
    user_id: str,
    db: Session = Depends(get_db),
    admin: bool = Security(verify_admin_key)
):

    result = erase_user_data(
        db,
        user_id
    )

    return {
        "message": "User data erasure completed",
        **result
    }


# --------------------------------------------------
# ADMIN AUDIT LOG RETENTION
# --------------------------------------------------

@app.post("/maintenance/purge-audit-logs")
def purge_audit_logs(
    retention_days: int | None = Query(
        default=None,
        ge=1,
        le=3650
    ),
    db: Session = Depends(get_db),
    admin: bool = Security(verify_admin_key)
):

    days = (
        retention_days
        if retention_days is not None
        else configured_audit_retention_days()
    )

    deleted = purge_expired_audit_logs(
        db,
        days
    )

    return {
        "success": True,
        "retention_days": days,
        "deleted_records": deleted
    }
