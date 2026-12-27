from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.consent.models import Consent


def grant_consent(
    db: Session,
    user_id: str,
    purpose: str,
    notice_version: str = "1.0"
):
    consent = Consent(
        user_id=user_id,
        purpose=purpose,
        notice_version=notice_version,
        granted=True
    )

    db.add(consent)
    db.commit()
    db.refresh(consent)

    return consent


def has_consent(db: Session, user_id: str, purpose: str):
    return (
        db.query(Consent)
        .filter(
            Consent.user_id == user_id,
            Consent.purpose == purpose,
            Consent.granted == True,
            Consent.withdrawn_at.is_(None)
        )
        .first()
        is not None
    )


def withdraw_consent(db: Session, user_id: str, purpose: str):
    consents = (
        db.query(Consent)
        .filter(
            Consent.user_id == user_id,
            Consent.purpose == purpose,
            Consent.granted == True,
            Consent.withdrawn_at.is_(None)
        )
        .all()
    )

    for consent in consents:
        consent.granted = False
        consent.withdrawn_at = datetime.now(timezone.utc)

    db.commit()
    return len(consents)