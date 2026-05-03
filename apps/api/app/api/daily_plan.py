from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import DailyPlanItemRecord
from app.services.audit_logger import record_audit_event

router = APIRouter(prefix="/daily-plan", tags=["daily-plan"])
VALID_STATUSES = {"pending", "confirmed", "rejected"}


class DailyPlanItemIn(BaseModel):
    plan_date: str | None = None
    symbol: str
    name: str = ""
    action: str
    strategy: str
    reason: str = ""
    source: str = "daily_plan"
    status: str = "pending"
    note: str | None = None
    actor: str = "user"


@router.get("/items")
def daily_plan_items(plan_date: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    safe_date = plan_date or date.today().isoformat()
    rows = (
        db.query(DailyPlanItemRecord)
        .filter(DailyPlanItemRecord.plan_date == safe_date)
        .order_by(DailyPlanItemRecord.id.desc())
        .all()
    )
    return [_payload(row) for row in rows]


@router.post("/items")
def upsert_daily_plan_item(payload: DailyPlanItemIn, db: Session = Depends(get_db)) -> dict[str, object]:
    status = payload.status.lower()
    if status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="invalid daily plan status")
    plan_date = payload.plan_date or date.today().isoformat()
    symbol = payload.symbol.upper()
    row = (
        db.query(DailyPlanItemRecord)
        .filter(
            DailyPlanItemRecord.plan_date == plan_date,
            DailyPlanItemRecord.symbol == symbol,
            DailyPlanItemRecord.action == payload.action,
            DailyPlanItemRecord.strategy == payload.strategy,
        )
        .one_or_none()
    )
    if row is None:
        row = DailyPlanItemRecord(
            plan_date=plan_date,
            symbol=symbol,
            name=payload.name,
            action=payload.action,
            strategy=payload.strategy,
            reason=payload.reason,
            source=payload.source,
        )
        db.add(row)
    row.name = payload.name
    row.reason = payload.reason
    row.source = payload.source
    row.status = status
    row.note = payload.note
    record_audit_event(
        db,
        action=f"daily_plan_{status}",
        target_type="daily_plan_item",
        target_id=symbol,
        actor=payload.actor,
        detail=f"date={plan_date};action={payload.action};strategy={payload.strategy};reason={payload.reason}",
    )
    db.commit()
    db.refresh(row)
    return _payload(row)


def _payload(row: DailyPlanItemRecord) -> dict[str, object]:
    return {
        "id": row.id,
        "plan_date": row.plan_date,
        "symbol": row.symbol,
        "name": row.name,
        "action": row.action,
        "strategy": row.strategy,
        "reason": row.reason,
        "source": row.source,
        "status": row.status,
        "note": row.note,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }
