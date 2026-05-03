from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import DailyPlanItemRecord
from app.services.audit_logger import record_audit_event

router = APIRouter(prefix="/daily-plan", tags=["daily-plan"])
VALID_STATUSES = {"pending", "confirmed", "rejected"}
VALID_EXECUTION_STATUSES = {"unreviewed", "executed", "not_executed"}
VALID_OUTCOME_STATUSES = {"unreviewed", "hit", "miss", "skipped"}


class DailyPlanItemIn(BaseModel):
    plan_date: str | None = None
    symbol: str
    name: str = ""
    action: str
    strategy: str
    reason: str = ""
    source: str = "daily_plan"
    status: str = "pending"
    execution_status: str | None = None
    outcome_status: str | None = None
    outcome_return: float | None = None
    note: str | None = None
    outcome_note: str | None = None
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


@router.get("/summary")
def daily_plan_summary(plan_date: str | None = None, db: Session = Depends(get_db)) -> dict[str, object]:
    rows = daily_plan_items(plan_date=plan_date, db=db)
    return {
        "plan_date": plan_date or date.today().isoformat(),
        "total": len(rows),
        "confirmed": _count(rows, "status", "confirmed"),
        "rejected": _count(rows, "status", "rejected"),
        "executed": _count(rows, "execution_status", "executed"),
        "hit": _count(rows, "outcome_status", "hit"),
        "miss": _count(rows, "outcome_status", "miss"),
        "hit_rate": _hit_rate(rows),
    }


@router.post("/items")
def upsert_daily_plan_item(payload: DailyPlanItemIn, db: Session = Depends(get_db)) -> dict[str, object]:
    status = payload.status.lower()
    if status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="invalid daily plan status")
    execution_status = payload.execution_status.lower() if payload.execution_status else None
    outcome_status = payload.outcome_status.lower() if payload.outcome_status else None
    if execution_status is not None and execution_status not in VALID_EXECUTION_STATUSES:
        raise HTTPException(status_code=400, detail="invalid daily plan execution status")
    if outcome_status is not None and outcome_status not in VALID_OUTCOME_STATUSES:
        raise HTTPException(status_code=400, detail="invalid daily plan outcome status")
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
    if execution_status is not None:
        row.execution_status = execution_status
    if outcome_status is not None:
        row.outcome_status = outcome_status
    if payload.outcome_return is not None:
        row.outcome_return = payload.outcome_return
    row.note = payload.note
    row.outcome_note = payload.outcome_note
    record_audit_event(
        db,
        action=f"daily_plan_{outcome_status or execution_status or status}",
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
        "execution_status": row.execution_status,
        "outcome_status": row.outcome_status,
        "outcome_return": row.outcome_return,
        "note": row.note,
        "outcome_note": row.outcome_note,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _count(rows: list[dict[str, object]], key: str, value: str) -> int:
    return sum(1 for row in rows if row.get(key) == value)


def _hit_rate(rows: list[dict[str, object]]) -> float:
    reviewed = [row for row in rows if row.get("outcome_status") in {"hit", "miss"}]
    if not reviewed:
        return 0.0
    return _count(reviewed, "outcome_status", "hit") / len(reviewed)
