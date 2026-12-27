from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, Boolean

from app.consent.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(String, nullable=False, index=True)
    purpose = Column(String, nullable=False)

    action = Column(String, nullable=False)
    status = Column(String, nullable=False)

    pii_detected = Column(Integer, default=0)

    timestamp = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )