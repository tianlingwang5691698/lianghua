from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AuditLogRecord, FillRecord, OrderRecord, PaperRunResultRecord, PositionRecord
from app.services.paper_signal_executor import execute_latest_signal
from app.services.paper_runner import run_sample_paper_trading

router = APIRouter(prefix="/paper", tags=["paper"])


@router.get("/account")
def account() -> dict[str, float]:
    return {"cash": 0.0, "market_value": 0.0, "total_assets": 0.0}


@router.get("/positions")
def positions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(PositionRecord).order_by(PositionRecord.symbol).all()
    return [
        {
            "symbol": row.symbol,
            "quantity": row.quantity,
            "available_quantity": row.available_quantity,
            "avg_cost": float(row.avg_cost),
        }
        for row in rows
    ]


@router.get("/orders")
def orders(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(OrderRecord).order_by(OrderRecord.id.desc()).all()
    return [
        {
            "id": row.id,
            "symbol": row.symbol,
            "side": row.side,
            "quantity": row.quantity,
            "price": float(row.price) if row.price is not None else None,
            "status": row.status,
            "source": row.source,
            "reason": row.reason,
        }
        for row in rows
    ]


@router.get("/fills")
def fills(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(FillRecord).order_by(FillRecord.id.desc()).all()
    return [
        {
            "id": row.id,
            "order_id": row.order_id,
            "symbol": row.symbol,
            "side": row.side,
            "quantity": row.quantity,
            "price": float(row.price),
        }
        for row in rows
    ]


@router.get("/runs")
def runs(limit: int = 20, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 100)
    rows = db.query(PaperRunResultRecord).order_by(PaperRunResultRecord.id.desc()).limit(safe_limit).all()
    return [
        {
            "id": row.id,
            "strategy": row.strategy,
            "symbol": row.symbol,
            "initial_cash": float(row.initial_cash),
            "final_cash": float(row.final_cash),
            "return_rate": float(row.return_rate),
            "order_count": row.order_count,
            "filled_order_count": row.filled_order_count,
            "rejected_order_count": row.rejected_order_count,
            "position_count": row.position_count,
            "evaluation_status": row.evaluation_status,
            "evaluation_reason": row.evaluation_reason,
            "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


@router.get("/report")
def report(limit: int = 20, db: Session = Depends(get_db)) -> dict[str, object]:
    safe_limit = min(max(limit, 1), 100)
    run_rows = db.query(PaperRunResultRecord).order_by(PaperRunResultRecord.id.desc()).limit(safe_limit).all()
    audit_rows = db.query(AuditLogRecord).order_by(AuditLogRecord.id.desc()).limit(safe_limit).all()
    passed = sum(1 for row in run_rows if row.evaluation_status == "pass")
    failed = sum(1 for row in run_rows if row.evaluation_status == "fail")

    return {
        "summary": {
            "run_count": len(run_rows),
            "passed": passed,
            "failed": failed,
            "latest_evaluation": run_rows[0].evaluation_status if run_rows else "none",
        },
        "runs": [
            {
                "id": row.id,
                "strategy": row.strategy,
                "symbol": row.symbol,
                "return_rate": float(row.return_rate),
                "filled_order_count": row.filled_order_count,
                "rejected_order_count": row.rejected_order_count,
                "evaluation_status": row.evaluation_status,
                "evaluation_reason": row.evaluation_reason,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in run_rows
        ],
        "audit_logs": [
            {
                "id": row.id,
                "action": row.action,
                "target_type": row.target_type,
                "detail": row.detail,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in audit_rows
        ],
    }


@router.post("/run-sample")
def run_sample(db: Session = Depends(get_db)) -> dict[str, object]:
    result = run_sample_paper_trading(db)
    if result.get("blocked"):
        raise HTTPException(status_code=409, detail=result)
    return result


@router.post("/execute-signal")
def execute_signal(
    symbol: str = "000001.SZ",
    period: str = "day",
    strategy: str = "moving_average_cross",
    db: Session = Depends(get_db),
) -> dict[str, object]:
    result = execute_latest_signal(db, symbol=symbol, period=period, strategy=strategy)
    if result.get("status") == "blocked":
        raise HTTPException(status_code=409, detail=result)
    return result
