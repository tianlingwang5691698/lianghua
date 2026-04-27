from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import AuditLogRecord, Base
from app.services.audit_logger import record_audit_event


def test_record_audit_event_persists_system_event() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session = Session(engine)

    record_audit_event(
        session,
        action="config_check",
        target_type="startup",
        detail="STATUS=ok",
    )
    session.commit()

    record = session.query(AuditLogRecord).one()
    assert record.actor == "system"
    assert record.action == "config_check"
    assert record.target_type == "startup"
    assert record.detail == "STATUS=ok"
