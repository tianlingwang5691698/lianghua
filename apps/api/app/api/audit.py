from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AuditLogRecord

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs")
def audit_logs(limit: int = 20, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 100)
    rows = db.query(AuditLogRecord).order_by(AuditLogRecord.id.desc()).limit(safe_limit).all()
    return [
        {
            "id": row.id,
            "actor": row.actor,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "detail": row.detail,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
