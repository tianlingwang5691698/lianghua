from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.data import bars as market_bars, symbol_name
from app.core.config import settings
from app.core.database import get_db
from app.models import AuditLogRecord, FillRecord, OrderRecord, PaperRunResultRecord, PositionRecord
from app.services.paper_signal_executor import execute_latest_signal
from app.services.paper_auto_trader import paper_auto_trader
from app.services.paper_runner import run_sample_paper_trading
from app.services.audit_logger import record_audit_event

router = APIRouter(prefix="/paper", tags=["paper"])


class PaperAutoControlRequest(BaseModel):
    enabled: bool


@router.get("/account")
def account(db: Session = Depends(get_db)) -> dict[str, float]:
    fills = db.query(FillRecord).all()
    positions = db.query(PositionRecord).all()
    buy_amount = sum(float(row.price) * row.quantity for row in fills if row.side == "buy")
    sell_amount = sum(float(row.price) * row.quantity for row in fills if row.side == "sell")
    cost_value = sum(float(row.avg_cost) * row.quantity for row in positions)
    market_value = sum(_latest_price(row.symbol, float(row.avg_cost)) * row.quantity for row in positions)
    cash = settings.paper_initial_cash - buy_amount + sell_amount
    return {
        "cash": cash,
        "market_value": market_value,
        "total_assets": cash + market_value,
        "unrealized_pnl": market_value - cost_value,
    }


@router.get("/positions")
def positions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(PositionRecord).filter(PositionRecord.quantity != 0).order_by(PositionRecord.symbol).all()
    return [_position_payload(row) for row in rows]


@router.get("/closed-positions")
def closed_positions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(PositionRecord).filter(PositionRecord.quantity == 0).order_by(PositionRecord.symbol).all()
    return [_position_payload(row) for row in rows]


def _position_payload(row: PositionRecord) -> dict[str, object]:
    avg_cost = float(row.avg_cost)
    latest_price = _latest_price(row.symbol, avg_cost)
    market_value = latest_price * row.quantity
    cost_value = avg_cost * row.quantity
    unrealized_pnl = market_value - cost_value
    return {
        "symbol": row.symbol,
        "name": symbol_name(row.symbol),
        "quantity": row.quantity,
        "available_quantity": row.available_quantity,
        "avg_cost": avg_cost,
        "latest_price": latest_price,
        "market_value": market_value,
        "unrealized_pnl": unrealized_pnl,
        "pnl_rate": unrealized_pnl / cost_value if cost_value else 0.0,
    }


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
            "amount": float(row.price) * row.quantity,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


@router.get("/timeline")
def timeline(limit: int = 30, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 100)
    events: list[dict[str, object]] = []
    audit_rows = db.query(AuditLogRecord).order_by(AuditLogRecord.id.desc()).limit(safe_limit).all()
    order_rows = db.query(OrderRecord).order_by(OrderRecord.id.desc()).limit(safe_limit).all()
    fill_rows = db.query(FillRecord).order_by(FillRecord.id.desc()).limit(safe_limit).all()

    for row in audit_rows:
        events.append(
            {
                "id": f"audit-{row.id}",
                "type": _audit_event_type(row.action),
                "title": _audit_event_title(row.action),
                "detail": row.detail,
                "status": "info",
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )

    for row in order_rows:
        events.append(
            {
                "id": f"order-{row.id}",
                "type": "order",
                "title": f"委托 {row.side} {row.symbol}",
                "detail": f"数量={row.quantity};价格={float(row.price) if row.price is not None else '--'}",
                "status": row.status,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )

    for row in fill_rows:
        events.append(
            {
                "id": f"fill-{row.id}",
                "type": "fill",
                "title": f"成交 {row.side} {row.symbol}",
                "detail": f"数量={row.quantity};价格={float(row.price)}",
                "status": "filled",
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )

    return sorted(events, key=lambda item: str(item["created_at"] or ""), reverse=True)[:safe_limit]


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


@router.get("/auto/status")
def auto_status() -> dict[str, object]:
    return paper_auto_trader.status()


@router.get("/auto/performance")
def auto_performance(db: Session = Depends(get_db)) -> dict[str, object]:
    rows = (
        db.query(FillRecord, OrderRecord)
        .join(OrderRecord, FillRecord.order_id == OrderRecord.id)
        .filter(OrderRecord.source == "paper_auto_5m")
        .order_by(FillRecord.id)
        .all()
    )
    holdings: dict[str, tuple[int, float]] = {}
    closed_returns: list[float] = []
    realized_pnl = 0.0
    for fill, _order in rows:
        price = float(fill.price)
        quantity = int(fill.quantity)
        current_quantity, current_cost = holdings.get(fill.symbol, (0, 0.0))
        if fill.side == "buy":
            next_quantity = current_quantity + quantity
            next_cost = ((current_quantity * current_cost) + (quantity * price)) / next_quantity
            holdings[fill.symbol] = (next_quantity, next_cost)
            continue
        matched = min(quantity, current_quantity)
        if matched <= 0 or current_cost <= 0:
            continue
        pnl = (price - current_cost) * matched
        realized_pnl += pnl
        closed_returns.append(pnl / (current_cost * matched))
        remaining = current_quantity - matched
        holdings[fill.symbol] = (remaining, current_cost if remaining else 0.0)
    wins = sum(1 for value in closed_returns if value > 0)
    losses = sum(1 for value in closed_returns if value < 0)
    closed = len(closed_returns)
    return {
        "closed_trades": closed,
        "wins": wins,
        "losses": losses,
        "win_rate": wins / closed if closed else 0.0,
        "average_return": sum(closed_returns) / closed if closed else 0.0,
        "realized_pnl": realized_pnl,
    }


@router.post("/auto/control")
def auto_control(request: PaperAutoControlRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    status = paper_auto_trader.set_enabled(request.enabled)
    record_audit_event(
        db,
        action="paper_auto_enabled" if request.enabled else "paper_auto_disabled",
        target_type="paper_auto",
        detail="period=5m;ma=77/99",
    )
    db.commit()
    return status


@router.post("/auto/test-notification")
def auto_test_notification() -> dict[str, object]:
    return paper_auto_trader.send_test_notification()


def _audit_event_type(action: str) -> str:
    if action.startswith("market_cache_"):
        return "market"
    if "risk" in action or "blocked" in action or "rejected" in action:
        return "risk"
    if action.startswith("paper_auto_"):
        return "signal"
    if "signal" in action:
        return "signal"
    return "audit"


def _audit_event_title(action: str) -> str:
    return {
        "paper_signal_executed": "策略信号处理",
        "paper_signal_blocked": "策略信号拦截",
        "paper_order_rejected": "风控/券商拒单",
        "sample_paper_run_completed": "样例模拟盘完成",
        "sample_paper_run_blocked": "样例模拟盘拦截",
        "paper_auto_trade_executed": "5分钟自动虚拟交易",
        "paper_auto_signal_skipped": "5分钟自动信号跳过",
        "paper_auto_enabled": "自动虚拟交易开启",
        "paper_auto_disabled": "自动虚拟交易关闭",
        "paper_mobile_notification_sent": "个人微信提醒已发送",
        "paper_mobile_notification_failed": "个人微信提醒发送失败",
        "market_cache_warm_completed": "行情缓存刷新完成",
        "market_cache_warm_failed": "行情缓存刷新失败",
    }.get(action, action)


def _latest_price(symbol: str, fallback: float) -> float:
    rows = market_bars(symbol=symbol, limit=1)
    if not rows:
        return fallback
    try:
        return float(rows[-1]["close"])
    except (KeyError, TypeError, ValueError):
        return fallback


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
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    result = execute_latest_signal(
        db,
        symbol=symbol,
        period=period,
        strategy=strategy,
        strategy_params={
            "breakout_lookback": breakout_lookback,
            "volume_multiplier": volume_multiplier,
            "exit_mode": exit_mode,
            "stop_loss_pct": stop_loss_pct,
        },
    )
    if result.get("status") == "blocked":
        raise HTTPException(status_code=409, detail=result)
    return result
