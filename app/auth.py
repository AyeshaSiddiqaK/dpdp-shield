import hashlib
import secrets

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.consent.database import get_db
from app.consent.models import UserCredential


user_api_header = APIKeyHeader(
    name="X-User-Key",
    auto_error=False,
    scheme_name="UserAPIKey"
)


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(
        api_key.encode("utf-8")
    ).hexdigest()


def register_user(db: Session, user_id: str):
    existing_user = (
        db.query(UserCredential)
        .filter(UserCredential.user_id == user_id)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="User is already registered."
        )

    raw_api_key = secrets.token_urlsafe(32)

    credential = UserCredential(
        user_id=user_id,
        api_key_hash=hash_api_key(raw_api_key)
    )

    db.add(credential)
    db.commit()

    return raw_api_key


def get_authenticated_user(
    api_key: str = Security(user_api_header),
    db: Session = Depends(get_db)
):
    if not api_key:
        raise HTTPException(
            status_code=401,
            detail="User API key required."
        )

    credential = (
        db.query(UserCredential)
        .filter(
            UserCredential.api_key_hash == hash_api_key(api_key)
        )
        .first()
    )

    if not credential:
        raise HTTPException(
            status_code=401,
            detail="Invalid user API key."
        )

    return credential.user_id


def rotate_user_key(db: Session, user_id: str):
    credential = (
        db.query(UserCredential)
        .filter(UserCredential.user_id == user_id)
        .first()
    )

    if not credential:
        raise HTTPException(
            status_code=404,
            detail="User credentials not found."
        )

    new_api_key = secrets.token_urlsafe(32)

    credential.api_key_hash = hash_api_key(new_api_key)

    db.commit()

    return new_api_key


def revoke_user_key(db: Session, user_id: str):
    credential = (
        db.query(UserCredential)
        .filter(UserCredential.user_id == user_id)
        .first()
    )

    if not credential:
        raise HTTPException(
            status_code=404,
            detail="User credentials not found."
        )

    db.delete(credential)
    db.commit()

    return True