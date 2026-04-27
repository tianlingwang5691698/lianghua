from sqlalchemy.orm import Session

from app.models import AuditLogRecord


def record_audit_event(
    session: Session,
    action: str,
    target_type: str,
    *,
    actor: str = "system",
    target_id: str | None = None,
    detail: str | None = None,
) -> AuditLogRecord:
    record = AuditLogRecord(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
    )
    session.add(record)
    return record
