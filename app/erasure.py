from sqlalchemy.orm import Session

from app.consent.models import Consent, UserCredential
from app.audit import AuditLog


def erase_user_data(db: Session, user_id: str):
    # Delete consent records
    consent_count = (
        db.query(Consent)
        .filter(Consent.user_id == user_id)
        .delete(synchronize_session=False)
    )

    # Delete audit records
    audit_count = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user_id)
        .delete(synchronize_session=False)
    )

    # Delete user API credentials
    credential_count = (
        db.query(UserCredential)
        .filter(UserCredential.user_id == user_id)
        .delete(synchronize_session=False)
    )

    db.commit()

    return {
        "user_id": user_id,
        "consent_records_deleted": consent_count,
        "audit_records_deleted": audit_count,
        "credentials_deleted": credential_count,
        "success": True
    }