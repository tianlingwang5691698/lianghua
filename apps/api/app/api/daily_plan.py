from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.data import bars as market_bars
from app.core.database import get_db
from app.models import DailyPlanItemRecord
from app.services.audit_logger import record_audit_event
from strategy_optimizer.rank_elite_pool import rank_elite_pool

router = APIRouter(prefix="/daily-plan", tags=["daily-plan"])
VALID_STATUSES = {"pending", "confirmed", "rejected"}
VALID_EXECUTION_STATUSES = {"unreviewed", "executed", "not_executed"}
VALID_OUTCOME_STATUSES = {"unreviewed", "hit", "miss", "skipped"}
ELITE_30M_5PCT_TOP = 12
ELITE_30M_5PCT_CANDIDATE_ID = "optimized_30m_elite_top12_candidate"
ELITE_30M_5PCT_METRICS = {
    "average_return": 0.0524,
    "win_rate": 0.8298,
    "closed_trades": 4.0833,
    "max_drawdown": 0.0302,
    "average_holding_days": 4.6634,
}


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


class DailyPlanAutoReviewIn(BaseModel):
    plan_date: str | None = None
    actor: str = "system"
    force: bool = False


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
    return _summary_payload(plan_date or date.today().isoformat(), rows)


@router.get("/history")
def daily_plan_history(limit: int = 30, db: Session = Depends(get_db)) -> dict[str, object]:
    safe_limit = min(max(limit, 1), 120)
    plan_dates = [
        row[0]
        for row in (
            db.query(DailyPlanItemRecord.plan_date)
            .distinct()
            .order_by(DailyPlanItemRecord.plan_date.desc())
            .limit(safe_limit)
            .all()
        )
    ]
    days = []
    for plan_date in plan_dates:
        rows = [
            _payload(row)
            for row in (
                db.query(DailyPlanItemRecord)
                .filter(DailyPlanItemRecord.plan_date == plan_date)
                .order_by(DailyPlanItemRecord.id.desc())
                .all()
            )
        ]
        days.append(_summary_payload(plan_date, rows))
    reviewed_days = [row for row in days if row["reviewed"]]
    all_rows = [item for day in days for item in day["items"]]
    return {
        "days": days,
        "strategies": _strategy_summaries(all_rows),
        "total_days": len(days),
        "reviewed_days": len(reviewed_days),
        "avg_hit_rate": sum(float(row["hit_rate"]) for row in reviewed_days) / len(reviewed_days) if reviewed_days else 0.0,
        "avg_return": sum(float(row["avg_return"]) for row in reviewed_days) / len(reviewed_days) if reviewed_days else 0.0,
    }


@router.get("/elite-pool")
def daily_plan_elite_pool(period: str = "30m", top: int = ELITE_30M_5PCT_TOP) -> dict[str, object]:
    safe_period = period if period in {"30m", "60m"} else "30m"
    safe_top = min(max(top, 1), 30)
    rows = rank_elite_pool(period=safe_period, top=safe_top)
    applicable_top = ELITE_30M_5PCT_TOP if safe_period == "30m" else None
    return {
        "period": safe_period,
        "top": safe_top,
        "count": len(rows),
        "mode": "research_only_elite_strength_pool",
        "candidate_id": ELITE_30M_5PCT_CANDIDATE_ID if safe_period == "30m" else "",
        "applicable_pool_top": applicable_top,
        "label": f"{safe_period} 动态精英池 Top {applicable_top}" if applicable_top else f"{safe_period} elite 候选池",
        "selection_rule": "按最新本地日线缓存的 MA20/MA60 趋势、20日动量、5日动量、量比排名；更新缓存后排名会变化。",
        "metrics": ELITE_30M_5PCT_METRICS if safe_period == "30m" else {},
        "rows": rows,
    }


@router.post("/auto-review")
def auto_review_daily_plan(payload: DailyPlanAutoReviewIn, db: Session = Depends(get_db)) -> dict[str, object]:
    plan_date = payload.plan_date or date.today().isoformat()
    rows = (
        db.query(DailyPlanItemRecord)
        .filter(DailyPlanItemRecord.plan_date == plan_date)
        .order_by(DailyPlanItemRecord.id.asc())
        .all()
    )
    reviewed = 0
    skipped = 0
    for row in rows:
        if row.status == "rejected" or row.execution_status == "not_executed":
            row.outcome_status = "skipped"
            skipped += 1
            continue
        if row.outcome_status != "unreviewed" and not payload.force:
            skipped += 1
            continue
        result = _next_day_return(row.symbol, plan_date)
        if result is None:
            skipped += 1
            continue
        row.outcome_return = result["return_rate"]
        row.outcome_status = "hit" if result["return_rate"] > 0 else "miss"
        row.outcome_note = f"auto next-day close: {result['entry_date']}->{result['exit_date']}"
        reviewed += 1
        record_audit_event(
            db,
            action=f"daily_plan_auto_{row.outcome_status}",
            target_type="daily_plan_item",
            target_id=row.symbol,
            actor=payload.actor,
            detail=f"date={plan_date};return={result['return_rate']:.6f};entry={result['entry_date']};exit={result['exit_date']}",
        )
    db.commit()
    return {
        "plan_date": plan_date,
        "reviewed": reviewed,
        "skipped": skipped,
        **daily_plan_summary(plan_date=plan_date, db=db),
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


def _summary_payload(plan_date: str, rows: list[dict[str, object]]) -> dict[str, object]:
    reviewed = [row for row in rows if row.get("outcome_status") in {"hit", "miss"}]
    returns = [float(row["outcome_return"]) for row in reviewed if row.get("outcome_return") is not None]
    return {
        "plan_date": plan_date,
        "total": len(rows),
        "confirmed": _count(rows, "status", "confirmed"),
        "rejected": _count(rows, "status", "rejected"),
        "executed": _count(rows, "execution_status", "executed"),
        "reviewed": len(reviewed),
        "hit": _count(rows, "outcome_status", "hit"),
        "miss": _count(rows, "outcome_status", "miss"),
        "hit_rate": _hit_rate(rows),
        "avg_return": sum(returns) / len(returns) if returns else 0.0,
        "items": rows,
    }


def _strategy_summaries(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    strategies = sorted({str(row.get("strategy") or "unknown") for row in rows})
    summaries = []
    for strategy in strategies:
        strategy_rows = [row for row in rows if str(row.get("strategy") or "unknown") == strategy]
        reviewed = [row for row in strategy_rows if row.get("outcome_status") in {"hit", "miss"}]
        returns = [float(row["outcome_return"]) for row in reviewed if row.get("outcome_return") is not None]
        summaries.append({
            "strategy": strategy,
            "total": len(strategy_rows),
            "confirmed": _count(strategy_rows, "status", "confirmed"),
            "executed": _count(strategy_rows, "execution_status", "executed"),
            "reviewed": len(reviewed),
            "hit": _count(strategy_rows, "outcome_status", "hit"),
            "miss": _count(strategy_rows, "outcome_status", "miss"),
            "hit_rate": _hit_rate(strategy_rows),
            "avg_return": sum(returns) / len(returns) if returns else 0.0,
        })
    return summaries


def _next_day_return(symbol: str, plan_date: str) -> dict[str, object] | None:
    rows = market_bars(symbol=symbol, period="day", limit=20000)
    daily_rows = sorted(
        [
            row for row in rows
            if isinstance(row.get("trade_date"), str) and " " not in str(row.get("trade_date"))
        ],
        key=lambda row: str(row["trade_date"]),
    )
    entry_index = next((index for index, row in enumerate(daily_rows) if str(row["trade_date"]) >= plan_date), None)
    if entry_index is None or entry_index + 1 >= len(daily_rows):
        return None
    entry = daily_rows[entry_index]
    exit_row = daily_rows[entry_index + 1]
    try:
        entry_close = float(entry["close"])
        exit_close = float(exit_row["close"])
    except (KeyError, TypeError, ValueError):
        return None
    if entry_close <= 0:
        return None
    return {
        "entry_date": str(entry["trade_date"]),
        "exit_date": str(exit_row["trade_date"]),
        "return_rate": exit_close / entry_close - 1,
    }
