from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from app.consent.database import Base


class Consent(Base):
    __tablename__ = "consents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True)
    purpose = Column(String, nullable=False)
    notice_version = Column(String, nullable=False)
    granted = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    withdrawn_at = Column(DateTime, nullable=True)


class UserCredential(Base):
    __tablename__ = "user_credentials"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        String,
        nullable=False,
        unique=True,
        index=True
    )

    api_key_hash = Column(
        String,
        nullable=False,
        unique=True
    )

    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )