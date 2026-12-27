import os
from datetime import datetime, timedelta, timezone

from app.audit import AuditLog


def configured_audit_retention_days():
    try:
        days = int(os.getenv("AUDIT_RETENTION_DAYS", "90"))
    except ValueError:
        days = 90

    return max(1, min(days, 3650))


def purge_expired_audit_logs(db, retention_days=None):
    days = (
        retention_days
        if retention_days is not None
        else configured_audit_retention_days()
    )

    days = max(1, min(int(days), 3650))

    # SQLite stores these DateTime values without timezone information.
    cutoff = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=days)
    )

    deleted = (
        db.query(AuditLog)
        .filter(AuditLog.timestamp < cutoff)
        .delete(synchronize_session=False)
    )

    db.commit()

    return deleted
