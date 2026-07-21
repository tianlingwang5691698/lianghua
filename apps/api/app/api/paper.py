from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.data import bars as market_bars, symbol_name
from app.core.config import settings
from app.core.database import get_db
from app.models import AuditLogRecord, FillRecord, OrderRecord, PaperRunResultRecord, PositionRecord
from app.services.paper_signal_executor import execute_latest_signal
from app.services.paper_auto_trader import paper_auto_trader
from app.services.paper_settlement import t1_sellable_quantities
from app.services.paper_runner import run_sample_paper_trading
from app.services.audit_logger import record_audit_event

router = APIRouter(prefix="/paper", tags=["paper"])
SHANGHAI = ZoneInfo("Asia/Shanghai")
AUTO_ORDER_SOURCES = {"paper_auto_5m", "paper_auto_weekly_15m", "paper_auto_continuation_5m"}


class PaperAutoControlRequest(BaseModel):
    enabled: bool


class PaperNotificationControlRequest(BaseModel):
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
    symbols = [row.symbol for row in rows]
    contexts = _paper_symbol_contexts(db, symbols)
    lifecycles = _paper_trade_lifecycles(db, symbols)
    sellable = t1_sellable_quantities(db, {row.symbol for row in rows})
    return [
        _position_payload(
            row,
            contexts.get(row.symbol, {}),
            lifecycles.get(row.symbol, {}),
            sellable.get(row.symbol, 0),
        )
        for row in rows
    ]


@router.get("/closed-positions")
def closed_positions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(PositionRecord).filter(PositionRecord.quantity == 0).order_by(PositionRecord.symbol).all()
    symbols = [row.symbol for row in rows]
    contexts = _paper_symbol_contexts(db, symbols)
    lifecycles = _paper_trade_lifecycles(db, symbols)
    return [_position_payload(row, contexts.get(row.symbol, {}), lifecycles.get(row.symbol, {})) for row in rows]


def _position_payload(
    row: PositionRecord,
    context: dict[str, object] | None = None,
    lifecycle: dict[str, object] | None = None,
    available_quantity: int | None = None,
) -> dict[str, object]:
    context = context or {}
    lifecycle = lifecycle or {}
    avg_cost = float(row.avg_cost)
    latest_price = _latest_price(row.symbol, avg_cost)
    market_value = latest_price * row.quantity
    cost_value = avg_cost * row.quantity
    unrealized_pnl = market_value - cost_value
    return {
        "symbol": row.symbol,
        "name": context.get("name") or symbol_name(row.symbol),
        "board_code": context.get("board_code") or "",
        "board_name": context.get("board_name") or "",
        "quantity": row.quantity,
        "available_quantity": min(row.quantity, available_quantity) if available_quantity is not None else row.available_quantity,
        "avg_cost": avg_cost,
        "latest_price": latest_price,
        "cost_value": cost_value,
        "market_value": market_value,
        "unrealized_pnl": unrealized_pnl,
        "pnl_rate": unrealized_pnl / cost_value if cost_value else 0.0,
        "buy_time": lifecycle.get("buy_time"),
        "sell_time": lifecycle.get("sell_time"),
        "buy_reason": lifecycle.get("buy_reason") or "--",
        "sell_reason": lifecycle.get("sell_reason") or "--",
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
    contexts = _paper_symbol_contexts(db, [row.symbol for row in rows])
    order_ids = {row.order_id for row in rows if row.order_id is not None}
    orders = {
        row.id: row
        for row in db.query(OrderRecord).filter(OrderRecord.id.in_(order_ids)).all()
    } if order_ids else {}
    return [
        {
            "id": row.id,
            "order_id": row.order_id,
            "symbol": row.symbol,
            "name": contexts.get(row.symbol, {}).get("name") or symbol_name(row.symbol),
            "board_code": _detail_value(orders[row.order_id].reason, "board_code") if row.order_id in orders else contexts.get(row.symbol, {}).get("board_code") or "",
            "board_name": _detail_value(orders[row.order_id].reason, "board") if row.order_id in orders else contexts.get(row.symbol, {}).get("board_name") or "",
            "side": row.side,
            "source": orders[row.order_id].source if row.order_id in orders else "paper",
            "quantity": row.quantity,
            "price": float(row.price),
            "amount": float(row.price) * row.quantity,
            "created_at": _shanghai_iso(row.created_at),
            "buy_time": _shanghai_iso(row.created_at) if row.side == "buy" else None,
            "sell_time": _shanghai_iso(row.created_at) if row.side == "sell" else None,
            "signal_time": _detail_value(orders[row.order_id].reason, "signal_time") if row.order_id in orders else None,
            "reason": _paper_trade_reason(orders[row.order_id].reason, row.side) if row.order_id in orders else _paper_trade_reason(None, row.side),
        }
        for row in rows
    ]


def _paper_symbol_names(db: Session, symbols: list[str]) -> dict[str, str]:
    return {symbol: str(context["name"]) for symbol, context in _paper_symbol_contexts(db, symbols).items()}


def _paper_symbol_contexts(db: Session, symbols: list[str]) -> dict[str, dict[str, str]]:
    requested = {symbol.upper() for symbol in symbols if symbol}
    if not requested:
        return {}
    contexts = {symbol: {"name": "", "board_code": "", "board_name": ""} for symbol in requested}
    order_rows = (
        db.query(OrderRecord)
        .filter(OrderRecord.symbol.in_(requested))
        .order_by(OrderRecord.id.desc())
        .all()
    )
    for row in order_rows:
        symbol = row.symbol.upper()
        context = contexts[symbol]
        candidate = _detail_value(row.reason, "name")
        if not context["name"] and _is_stock_name(candidate, symbol):
            context["name"] = candidate
        if not context["board_code"]:
            context["board_code"] = _detail_value(row.reason, "board_code")
            context["board_name"] = _detail_value(row.reason, "board")

    unresolved = {
        symbol for symbol, context in contexts.items()
        if not context["name"] or not context["board_code"]
    }
    if unresolved:
        try:
            from app.api.sector_tracker import _store

            store = _store()
            for sector in store.read_catalog():
                for member in store.read_members(str(sector.get("code") or "")):
                    symbol = str(member.get("symbol") or "").upper()
                    candidate = str(member.get("name") or "").strip()
                    if symbol not in unresolved:
                        continue
                    context = contexts[symbol]
                    if not context["name"] and _is_stock_name(candidate, symbol):
                        context["name"] = candidate
                    if not context["board_code"]:
                        context["board_code"] = str(sector.get("code") or "")
                        context["board_name"] = str(sector.get("name") or "")
                unresolved = {
                    symbol for symbol, context in contexts.items()
                    if not context["name"] or not context["board_code"]
                }
                if not unresolved:
                    break
        except Exception:
            pass

    for symbol in requested:
        contexts[symbol]["name"] = contexts[symbol]["name"] or symbol_name(symbol)
    return contexts


def _paper_trade_lifecycles(db: Session, symbols: list[str]) -> dict[str, dict[str, object]]:
    requested = {symbol.upper() for symbol in symbols if symbol}
    if not requested:
        return {}
    order_rows = (
        db.query(OrderRecord)
        .filter(OrderRecord.symbol.in_(requested), OrderRecord.status == "filled")
        .order_by(OrderRecord.id.desc())
        .all()
    )
    order_ids = {row.id for row in order_rows}
    fill_times = {
        row.order_id: row.created_at
        for row in db.query(FillRecord).filter(FillRecord.order_id.in_(order_ids)).all()
        if row.order_id is not None
    } if order_ids else {}
    lifecycles = {symbol: {} for symbol in requested}
    for row in order_rows:
        side = row.side if row.side in {"buy", "sell"} else ""
        if not side:
            continue
        lifecycle = lifecycles[row.symbol.upper()]
        if f"{side}_order_id" in lifecycle:
            continue
        lifecycle[f"{side}_order_id"] = row.id
        lifecycle[f"{side}_time"] = _shanghai_iso(fill_times.get(row.id) or row.created_at)
        lifecycle[f"{side}_reason"] = _paper_trade_reason(row.reason, side)
    for lifecycle in lifecycles.values():
        buy_id = int(lifecycle.get("buy_order_id") or 0)
        sell_id = int(lifecycle.get("sell_order_id") or 0)
        if buy_id > sell_id:
            lifecycle["sell_time"] = None
            lifecycle["sell_reason"] = None
    return lifecycles


def _paper_trade_reason(detail: str | None, side: str) -> str:
    action = "站上" if side == "buy" else "跌破"
    window = _detail_value(detail, "ma_window")
    exit_strategy = _detail_value(detail, "exit_strategy")
    ma_label = (
        "MA77/MA99"
        if exit_strategy == "completed_dual_ma_state_5m_15m"
        else f"MA{window}" if window else "MA77/MA99"
    )
    period = _detail_value(detail, "period") or ("5m" if "sector_ma77_99" in (detail or "") else "")
    period_label = {"5m": "5分钟", "15m": "15分钟", "30m": "30分钟", "60m": "60分钟", "day": "日线"}.get(period, "")
    board_name = _detail_value(detail, "board")
    if detail and ("sector_ma77_99" in detail or window):
        return f"{period_label}{action}{ma_label}{f' · {board_name}' if board_name else ''}"
    return f"策略{action}" if not detail else detail


def _shanghai_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    aware = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return aware.astimezone(SHANGHAI).isoformat(timespec="minutes")


def _detail_value(detail: str | None, key: str) -> str:
    prefix = f"{key}="
    for item in (detail or "").split(";"):
        if item.startswith(prefix):
            return item.removeprefix(prefix).strip()
    return ""


def _is_stock_name(value: str, symbol: str) -> bool:
    return bool(value and value != symbol and value != symbol.split(".")[0])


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
    return _auto_performance_payload(_auto_transaction_rows(db))


@router.get("/auto/transactions")
def auto_transactions(db: Session = Depends(get_db)) -> dict[str, object]:
    rows = _auto_transaction_rows(db)
    return {"rows": rows, "summary": _auto_performance_payload(rows)}


def _auto_performance_payload(rows: list[dict[str, object]]) -> dict[str, object]:
    closed_returns = [
        float(row["return_rate"])
        for row in rows
        if row["side"] == "sell" and row["return_rate"] is not None
    ]
    realized_pnl = sum(
        float(row["realized_pnl"])
        for row in rows
        if row["side"] == "sell" and row["realized_pnl"] is not None
    )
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


def _auto_transaction_rows(db: Session) -> list[dict[str, object]]:
    rows = (
        db.query(FillRecord, OrderRecord)
        .join(OrderRecord, FillRecord.order_id == OrderRecord.id)
        .filter(OrderRecord.source.in_(AUTO_ORDER_SOURCES))
        .order_by(FillRecord.id)
        .all()
    )
    contexts = _paper_symbol_contexts(db, [fill.symbol for fill, _order in rows])
    open_lots: dict[str, list[dict[str, float | int]]] = {}
    transactions: list[dict[str, object]] = []

    for fill, order in rows:
        price = float(fill.price)
        quantity = int(fill.quantity)
        realized_pnl: float | None = None
        return_rate: float | None = None
        if fill.side == "buy":
            open_lots.setdefault(fill.symbol, []).append({"quantity": quantity, "price": price})
        else:
            remaining = quantity
            matched_cost = 0.0
            lots = open_lots.setdefault(fill.symbol, [])
            while remaining > 0 and lots:
                lot = lots[0]
                matched = min(remaining, int(lot["quantity"]))
                matched_cost += matched * float(lot["price"])
                remaining -= matched
                lot["quantity"] = int(lot["quantity"]) - matched
                if int(lot["quantity"]) == 0:
                    lots.pop(0)
            matched_quantity = quantity - remaining
            if matched_quantity > 0 and matched_cost > 0:
                realized_pnl = (price * matched_quantity) - matched_cost
                return_rate = realized_pnl / matched_cost

        context = contexts.get(fill.symbol, {})
        transactions.append(
            {
                "id": fill.id,
                "order_id": fill.order_id,
                "symbol": fill.symbol,
                "name": context.get("name") or symbol_name(fill.symbol),
                "board_code": context.get("board_code") or "",
                "board_name": context.get("board_name") or "",
                "side": fill.side,
                "source": order.source,
                "quantity": quantity,
                "price": price,
                "amount": price * quantity,
                "trade_time": _shanghai_iso(fill.created_at),
                "signal_time": _detail_value(order.reason, "signal_time") or None,
                "reason": _paper_trade_reason(order.reason, fill.side),
                "realized_pnl": realized_pnl,
                "return_rate": return_rate,
            }
        )

    return list(reversed(transactions))


@router.get("/auto/trades")
def auto_trades(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    return _auto_trade_journal(db)


def _auto_trade_journal(db: Session) -> list[dict[str, object]]:
    rows = (
        db.query(FillRecord, OrderRecord)
        .join(OrderRecord, FillRecord.order_id == OrderRecord.id)
        .filter(OrderRecord.source.in_(AUTO_ORDER_SOURCES))
        .order_by(FillRecord.id)
        .all()
    )
    contexts = _paper_symbol_contexts(db, [fill.symbol for fill, _order in rows])
    open_lots: dict[str, list[dict[str, object]]] = {}
    journal: list[dict[str, object]] = []

    for fill, order in rows:
        if fill.side == "buy":
            open_lots.setdefault(fill.symbol, []).append(
                {"fill": fill, "order": order, "remaining": int(fill.quantity)}
            )
            continue

        remaining_to_sell = int(fill.quantity)
        lots = open_lots.setdefault(fill.symbol, [])
        while remaining_to_sell > 0 and lots:
            lot = lots[0]
            buy_fill = lot["fill"]
            buy_order = lot["order"]
            matched = min(remaining_to_sell, int(lot["remaining"]))
            journal.append(
                _closed_trade_payload(
                    buy_fill,
                    buy_order,
                    fill,
                    order,
                    matched,
                    contexts.get(fill.symbol, {}),
                )
            )
            remaining_to_sell -= matched
            lot["remaining"] = int(lot["remaining"]) - matched
            if int(lot["remaining"]) == 0:
                lots.pop(0)

        if remaining_to_sell > 0:
            journal.append(_unmatched_sell_payload(fill, order, remaining_to_sell, contexts.get(fill.symbol, {})))

    for symbol, lots in open_lots.items():
        for lot in lots:
            journal.append(
                _open_trade_payload(
                    lot["fill"],
                    lot["order"],
                    int(lot["remaining"]),
                    contexts.get(symbol, {}),
                )
            )

    return sorted(journal, key=lambda row: int(row["sort_id"]), reverse=True)


def _closed_trade_payload(
    buy_fill: FillRecord,
    buy_order: OrderRecord,
    sell_fill: FillRecord,
    sell_order: OrderRecord,
    quantity: int,
    context: dict[str, object],
) -> dict[str, object]:
    buy_price = float(buy_fill.price)
    sell_price = float(sell_fill.price)
    pnl = (sell_price - buy_price) * quantity
    return {
        **_trade_identity_payload(buy_fill.symbol, context),
        "id": f"{buy_fill.id}-{sell_fill.id}",
        "sort_id": sell_fill.id,
        "status": "closed",
        "quantity": quantity,
        "buy_price": buy_price,
        "sell_price": sell_price,
        "buy_amount": buy_price * quantity,
        "sell_amount": sell_price * quantity,
        "buy_time": _shanghai_iso(buy_fill.created_at),
        "sell_time": _shanghai_iso(sell_fill.created_at),
        "holding_minutes": _holding_minutes(buy_fill.created_at, sell_fill.created_at),
        "buy_reason": _paper_trade_reason(buy_order.reason, "buy"),
        "sell_reason": _paper_trade_reason(sell_order.reason, "sell"),
        "buy_signal_time": _detail_value(buy_order.reason, "signal_time") or None,
        "sell_signal_time": _detail_value(sell_order.reason, "signal_time") or None,
        "entry_strategy": _detail_value(buy_order.reason, "entry_strategy") or buy_order.source,
        "entry_variant": _detail_value(buy_order.reason, "entry_variant") or None,
        "exit_strategy": _detail_value(sell_order.reason, "exit_strategy") or sell_order.source,
        "leader_score": _optional_float(_detail_value(buy_order.reason, "leader_score")),
        "realized_pnl": pnl,
        "return_rate": pnl / (buy_price * quantity) if buy_price > 0 and quantity > 0 else 0.0,
    }


def _open_trade_payload(
    buy_fill: FillRecord,
    buy_order: OrderRecord,
    quantity: int,
    context: dict[str, object],
) -> dict[str, object]:
    buy_price = float(buy_fill.price)
    return {
        **_trade_identity_payload(buy_fill.symbol, context),
        "id": f"{buy_fill.id}-open",
        "sort_id": buy_fill.id,
        "status": "open",
        "quantity": quantity,
        "buy_price": buy_price,
        "sell_price": None,
        "buy_amount": buy_price * quantity,
        "sell_amount": None,
        "buy_time": _shanghai_iso(buy_fill.created_at),
        "sell_time": None,
        "holding_minutes": None,
        "buy_reason": _paper_trade_reason(buy_order.reason, "buy"),
        "sell_reason": None,
        "buy_signal_time": _detail_value(buy_order.reason, "signal_time") or None,
        "sell_signal_time": None,
        "entry_strategy": _detail_value(buy_order.reason, "entry_strategy") or buy_order.source,
        "entry_variant": _detail_value(buy_order.reason, "entry_variant") or None,
        "exit_strategy": None,
        "leader_score": _optional_float(_detail_value(buy_order.reason, "leader_score")),
        "realized_pnl": None,
        "return_rate": None,
    }


def _unmatched_sell_payload(
    sell_fill: FillRecord,
    sell_order: OrderRecord,
    quantity: int,
    context: dict[str, object],
) -> dict[str, object]:
    sell_price = float(sell_fill.price)
    return {
        **_trade_identity_payload(sell_fill.symbol, context),
        "id": f"unmatched-{sell_fill.id}",
        "sort_id": sell_fill.id,
        "status": "unmatched_sell",
        "quantity": quantity,
        "buy_price": None,
        "sell_price": sell_price,
        "buy_amount": None,
        "sell_amount": sell_price * quantity,
        "buy_time": None,
        "sell_time": _shanghai_iso(sell_fill.created_at),
        "holding_minutes": None,
        "buy_reason": None,
        "sell_reason": _paper_trade_reason(sell_order.reason, "sell"),
        "buy_signal_time": None,
        "sell_signal_time": _detail_value(sell_order.reason, "signal_time") or None,
        "entry_strategy": None,
        "entry_variant": None,
        "exit_strategy": _detail_value(sell_order.reason, "exit_strategy") or sell_order.source,
        "leader_score": None,
        "realized_pnl": None,
        "return_rate": None,
    }


def _trade_identity_payload(symbol: str, context: dict[str, object]) -> dict[str, object]:
    return {
        "symbol": symbol,
        "name": context.get("name") or symbol_name(symbol),
        "board_code": context.get("board_code") or "",
        "board_name": context.get("board_name") or "",
    }


def _holding_minutes(start: datetime | None, end: datetime | None) -> int | None:
    if start is None or end is None:
        return None
    return max(0, int((end - start).total_seconds() // 60))


def _optional_float(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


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


@router.post("/auto/notifications")
def auto_notifications(
    request: PaperNotificationControlRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    status = paper_auto_trader.set_mobile_notifications(request.enabled)
    record_audit_event(
        db,
        action="paper_mobile_notification_enabled" if request.enabled else "paper_mobile_notification_disabled",
        target_type="paper_mobile_notification",
        detail="provider=serverchan;source=dashboard",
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
        "paper_mobile_notification_enabled": "个人微信提醒已开启",
        "paper_mobile_notification_disabled": "个人微信提醒已停止",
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
