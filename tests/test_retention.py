from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.consent.database import Base
from app.audit import AuditLog
from app.retention import purge_expired_audit_logs


def test_purge_expired_audit_logs(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'retention.db'}"
    )

    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine)
    db = Session()

    old_time = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=120)
    )

    recent_time = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=2)
    )

    db.add_all([
        AuditLog(
            user_id="old-user",
            purpose="testing",
            action="LLM_REQUEST",
            status="SUCCESS",
            timestamp=old_time
        ),
        AuditLog(
            user_id="recent-user",
            purpose="testing",
            action="LLM_REQUEST",
            status="SUCCESS",
            timestamp=recent_time
        )
    ])

    db.commit()

    deleted = purge_expired_audit_logs(db, 90)

    assert deleted == 1
    assert db.query(AuditLog).count() == 1
    assert db.query(AuditLog).first().user_id == "recent-user"

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
