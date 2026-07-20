from __future__ import annotations

import asyncio
from datetime import datetime, time
from hashlib import sha256
from threading import Lock
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import AuditLogRecord, OrderRecord
from app.services.audit_logger import record_audit_event
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from app.services.paper_signal_executor import _load_broker, _risk_context
from app.services.risk_state import get_manual_stop
from packages.broker.paper import PaperBroker
from packages.core.entities import BrokerOrderResult, Order, OrderStatus, Side
from packages.risk.basic import BasicRiskManager, RiskConfig
from packages.research.notification import BotSendResult, send_markdown_to_bot


SHANGHAI = ZoneInfo("Asia/Shanghai")
AUTO_AUDIT_ACTIONS = {"paper_auto_trade_executed", "paper_auto_signal_skipped"}
SnapshotProvider = Callable[[], dict[str, object]]


class PaperAutoTrader:
    def __init__(self, snapshot_provider: SnapshotProvider | None = None) -> None:
        self._snapshot_provider = snapshot_provider
        self._enabled = settings.paper_auto_trading_enabled
        self._lock = Lock()
        self._state = "starting" if self._enabled else "disabled"
        self._last_poll_at: str | None = None
        self._last_market_time: str | None = None
        self._last_error: str | None = None
        self._last_mobile_status: str | None = None
        self._last_notified_error: str | None = None
        self._events: list[dict[str, object]] = []

    @property
    def enabled(self) -> bool:
        with self._lock:
            return self._enabled

    def set_enabled(self, enabled: bool) -> dict[str, object]:
        with self._lock:
            self._enabled = enabled
            self._state = "waiting" if enabled else "disabled"
            self._last_error = None
        from app.services.sector_quote_cache import sector_quote_cache

        if enabled:
            sector_quote_cache.activate_universe()
        else:
            sector_quote_cache.deactivate_universe()
        return self.status()

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": self._enabled,
                "state": self._state,
                "period": "5m",
                "short_ma": 77,
                "long_ma": 99,
                "poll_seconds": settings.paper_auto_poll_seconds,
                "initial_cash": settings.paper_initial_cash,
                "order_amount": settings.paper_auto_order_amount,
                "max_positions": settings.paper_auto_max_positions,
                "max_positions_per_board": settings.paper_auto_max_positions_per_board,
                "last_poll_at": self._last_poll_at,
                "last_market_time": self._last_market_time,
                "last_error": self._last_error,
                "mobile_notify_enabled": settings.paper_mobile_notify_enabled,
                "mobile_notify_configured": bool(settings.serverchan_sendkey),
                "last_mobile_status": self._last_mobile_status,
                "events": list(self._events),
            }

    async def run_forever(self) -> None:
        while True:
            if self.enabled:
                await asyncio.to_thread(self.poll_once)
            await asyncio.sleep(max(settings.paper_auto_poll_seconds, 1.0))

    def poll_once(self, *, now: datetime | None = None, force: bool = False) -> dict[str, object]:
        current = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
        self._set_runtime(last_poll_at=current.isoformat(timespec="seconds"), last_error=None)
        if not self.enabled:
            self._set_runtime(state="disabled")
            return self.status()
        if get_manual_stop():
            self._set_runtime(state="blocked")
            return self.status()
        if not force and not _is_market_window(current):
            self._set_runtime(state="market_closed")
            return self.status()

        try:
            snapshot = self._snapshot()
            alerts = _eligible_alerts(
                list(snapshot.get("alerts") or []),
                current,
                max_age_minutes=settings.paper_auto_signal_max_age_minutes,
            )
            with SessionLocal() as session:
                events = execute_auto_alerts(
                    session,
                    alerts,
                    order_amount=settings.paper_auto_order_amount,
                    max_positions=settings.paper_auto_max_positions,
                    max_positions_per_board=settings.paper_auto_max_positions_per_board,
                )
            self._notify_trade_events(events)
            self._set_runtime(
                state="watching",
                last_market_time=str(snapshot.get("quote_time") or "") or None,
                events=events,
            )
        except Exception as exc:
            error = str(exc)[:240]
            self._set_runtime(state="error", last_error=error)
            self._notify_runtime_error(error)
        return self.status()

    def send_test_notification(self) -> dict[str, object]:
        result = self._send_mobile(
            title="量化交易手机提醒测试",
            markdown="自动虚拟交易的个人微信提醒已经连接。",
            target_id=f"test-{datetime.now(SHANGHAI).strftime('%Y%m%d%H%M%S')}",
        )
        self._set_runtime(last_mobile_status=result.status)
        return _bot_result_payload(result)

    def _snapshot(self) -> dict[str, object]:
        if self._snapshot_provider is not None:
            return self._snapshot_provider()
        from app.api.sector_tracker import _store
        from app.models import PositionRecord
        from app.services.sector_quote_cache import sector_quote_cache

        sector_quote_cache.activate_universe()
        with SessionLocal() as session:
            held_symbols = [
                row.symbol
                for row in session.query(PositionRecord).filter(PositionRecord.quantity != 0).all()
            ]
        sector_quote_cache.focus_symbols(held_symbols)
        store = _store()
        catalog = store.read_catalog()
        if not catalog:
            raise RuntimeError("sector catalog is empty")
        return store.live_snapshot(
            catalog[0], period="5m", short_ma=77, long_ma=99, quote_map=sector_quote_cache.quotes()
        )

    def _set_runtime(self, **changes: object) -> None:
        with self._lock:
            for key, value in changes.items():
                if key == "events":
                    fresh = list(value or [])
                    self._events = (fresh + self._events)[:20]
                else:
                    setattr(self, f"_{key}", value)

    def _notify_trade_events(self, events: list[dict[str, object]]) -> None:
        for event in events:
            if event.get("status") == "skipped":
                continue
            side = "买入" if event.get("side") == "buy" else "卖出"
            status = "已成交" if event.get("status") == "filled" else "已拒单"
            result = self._send_mobile(
                title=f"虚拟盘{side} · {event.get('name') or event.get('symbol')}",
                markdown="\n".join(
                    [
                        f"### {status}",
                        f"- 板块：{event.get('board_name')}",
                        f"- 股票：{event.get('name') or event.get('symbol')}（{event.get('symbol')}）",
                        f"- 方向：{side}",
                        f"- 信号时间：{event.get('signal_time')}",
                        f"- 价格：{event.get('price')}",
                        f"- 数量：{event.get('quantity')}股",
                        f"- 订单：{event.get('order_id') or '--'}",
                    ]
                ),
                target_id=str(event.get("id") or "paper-auto"),
            )
            self._set_runtime(last_mobile_status=result.status)

    def _notify_runtime_error(self, error: str) -> None:
        if error == self._last_notified_error:
            return
        self._last_notified_error = error
        result = self._send_mobile(
            title="自动虚拟交易运行异常",
            markdown=f"### 自动交易已记录异常\n- 时间：{datetime.now(SHANGHAI).isoformat(timespec='seconds')}\n- 原因：{error}",
            target_id=sha256(error.encode("utf-8")).hexdigest(),
        )
        self._set_runtime(last_mobile_status=result.status)

    def _send_mobile(self, *, title: str, markdown: str, target_id: str) -> BotSendResult:
        webhook_url = (
            f"https://sctapi.ftqq.com/{settings.serverchan_sendkey}.send"
            if settings.serverchan_sendkey
            else ""
        )
        result = send_markdown_to_bot(
            title=title,
            markdown=markdown,
            webhook_url=webhook_url if settings.paper_mobile_notify_enabled else "",
            provider="serverchan",
            timeout=settings.report_bot_timeout,
        )
        try:
            with SessionLocal() as session:
                record_audit_event(
                    session,
                    action="paper_mobile_notification_sent" if result.ok else "paper_mobile_notification_failed",
                    target_type="paper_mobile_notification",
                    target_id=target_id[:64],
                    detail=f"provider=serverchan;status={result.status};configured={result.configured}",
                )
                session.commit()
        except Exception:
            pass
        return result


def execute_auto_alerts(
    session: Session,
    alerts: list[dict[str, object]],
    *,
    order_amount: float = 100_000.0,
    max_positions: int = 100,
    max_positions_per_board: int = 3,
) -> list[dict[str, object]]:
    if not alerts:
        return []
    broker = _load_broker(session)
    risk = BasicRiskManager(config=_auto_risk_config())
    processed = _processed_signal_ids(session, alerts)
    board_by_symbol = _active_board_by_symbol(session, broker)
    events: list[dict[str, object]] = []
    for alert in alerts:
        signal_id = _signal_id(alert)
        if signal_id in processed:
            continue
        event = _execute_alert(
            session,
            broker,
            risk,
            alert,
            signal_id,
            order_amount,
            max_positions,
            max_positions_per_board,
            board_by_symbol,
        )
        processed.add(signal_id)
        events.append(event)
        if event.get("status") == "filled":
            symbol = str(event.get("symbol"))
            if event.get("side") == "buy":
                board_by_symbol[symbol] = str(alert.get("board_code") or "")
            else:
                board_by_symbol.pop(symbol, None)
    sync_paper_positions(session, broker)
    session.commit()
    return events


def _execute_alert(
    session: Session,
    broker: PaperBroker,
    risk: BasicRiskManager,
    alert: dict[str, object],
    signal_id: str,
    order_amount: float,
    max_positions: int,
    max_positions_per_board: int,
    board_by_symbol: dict[str, str],
) -> dict[str, object]:
    symbol = str(alert["symbol"])
    direction = str(alert["direction"])
    side = Side.BUY if direction == "breakout" else Side.SELL
    position = broker.positions.get(symbol)
    current_quantity = position.quantity if position is not None else 0
    order_quantity = _target_order_quantity(float(alert["price"]), order_amount) if side == Side.BUY else current_quantity
    board_code = str(alert.get("board_code") or "")
    active_positions = sum(1 for row in broker.positions.values() if row.quantity > 0)
    board_positions = sum(1 for active_board in board_by_symbol.values() if active_board == board_code)
    skip_reason = None
    if side == Side.BUY and current_quantity > 0:
        skip_reason = "already_holding"
    elif side == Side.BUY and active_positions >= max_positions:
        skip_reason = "max_positions_reached"
    elif side == Side.BUY and board_positions >= max_positions_per_board:
        skip_reason = "max_board_positions_reached"
    elif side == Side.BUY and order_quantity <= 0:
        skip_reason = "invalid_order_amount"
    elif side == Side.SELL and current_quantity <= 0:
        skip_reason = "no_position"

    detail = _event_detail(alert, side, order_quantity)
    if skip_reason is not None:
        record_audit_event(
            session,
            action="paper_auto_signal_skipped",
            target_type="paper_auto_signal",
            target_id=signal_id,
            detail=f"{detail};reason={skip_reason}",
        )
        return _event_payload(alert, side, order_quantity, "skipped", skip_reason, signal_id)

    order = Order(
        symbol=symbol,
        side=side,
        quantity=order_quantity,
        price=float(alert["price"]),
    )
    if not risk.approve(order, _risk_context(session, broker, order)):
        result = BrokerOrderResult(order, OrderStatus.REJECTED, message="risk rejected auto signal order")
    else:
        result = broker.place_order(order)
    record = save_paper_order_result(
        session,
        result,
        source="paper_auto_5m",
        reason=f"sector_ma77_99;{detail}",
    )
    record_audit_event(
        session,
        action="paper_auto_trade_executed",
        target_type="paper_auto_signal",
        target_id=signal_id,
        detail=f"order_id={record.id};status={result.status.value};{detail}",
    )
    return _event_payload(
        alert,
        side,
        order_quantity,
        result.status.value,
        result.message or "sector_ma77_99",
        signal_id,
        order_id=record.id,
    )


def _eligible_alerts(
    alerts: list[dict[str, object]],
    now: datetime,
    *,
    max_age_minutes: int,
) -> list[dict[str, object]]:
    unique: dict[tuple[str, str, str], dict[str, object]] = {}
    for alert in alerts:
        if alert.get("entity_type") != "stock" or alert.get("period") != "5m":
            continue
        if alert.get("direction") not in {"breakout", "breakdown"}:
            continue
        if alert.get("alert_type") not in {"cross", "confirm"}:
            continue
        if not alert.get("trend_confirmed") or not alert.get("board_context_ok"):
            continue
        event_time = _parse_event_time(str(alert.get("time") or ""))
        if event_time is None or event_time.date() != now.date():
            continue
        age_minutes = (now - event_time).total_seconds() / 60
        if age_minutes < 0 or age_minutes > max_age_minutes:
            continue
        key = (str(alert["symbol"]), str(alert["direction"]), str(alert["time"]))
        current = unique.get(key)
        if current is None or alert.get("alert_type") == "confirm":
            unique[key] = alert

    latest_by_symbol: dict[str, dict[str, object]] = {}
    for alert in unique.values():
        symbol = str(alert["symbol"])
        current = latest_by_symbol.get(symbol)
        if current is None or str(alert.get("time")) > str(current.get("time")):
            latest_by_symbol[symbol] = alert
    ordered = sorted(
        latest_by_symbol.values(),
        key=lambda row: (
            str(row.get("direction")) == "breakout",
            str(row.get("time")),
            str(row.get("board_code")),
            -float(row.get("change_pct") or 0),
            str(row.get("symbol")),
        ),
    )
    return ordered


def _target_order_quantity(price: float, order_amount: float) -> int:
    if price <= 0 or order_amount <= 0:
        return 0
    return max(1, int(order_amount // price))


def _auto_risk_config() -> RiskConfig:
    return RiskConfig(
        max_order_quantity=settings.paper_auto_max_order_quantity,
        live_trading_enabled=False,
        manual_stop=get_manual_stop(),
        trading_mode="paper",
        max_single_position_ratio=1.0,
        max_total_position_ratio=1.0,
        daily_loss_limit=settings.daily_loss_limit,
    )


def _active_board_by_symbol(session: Session, broker: PaperBroker) -> dict[str, str]:
    board_by_symbol: dict[str, str] = {}
    for symbol, position in broker.positions.items():
        if position.quantity <= 0:
            continue
        row = (
            session.query(OrderRecord)
            .filter(
                OrderRecord.symbol == symbol,
                OrderRecord.side == "buy",
                OrderRecord.status == "filled",
                OrderRecord.source == "paper_auto_5m",
            )
            .order_by(OrderRecord.id.desc())
            .first()
        )
        board_by_symbol[symbol] = _detail_value(row.reason if row is not None else None, "board_code")
    return board_by_symbol


def _detail_value(detail: str | None, key: str) -> str:
    prefix = f"{key}="
    for item in (detail or "").split(";"):
        if item.startswith(prefix):
            return item.removeprefix(prefix)
    return ""


def _processed_signal_ids(session: Session, alerts: list[dict[str, object]]) -> set[str]:
    signal_ids = {_signal_id(alert) for alert in alerts}
    if not signal_ids:
        return set()
    rows = (
        session.query(AuditLogRecord.target_id)
        .filter(AuditLogRecord.action.in_(AUTO_AUDIT_ACTIONS), AuditLogRecord.target_id.in_(signal_ids))
        .all()
    )
    return {str(row[0]) for row in rows if row[0]}


def _signal_id(alert: dict[str, object]) -> str:
    raw = "|".join(
        [
            str(alert.get("symbol")),
            str(alert.get("direction")),
            str(alert.get("time")),
            "5m",
            "MA77/99",
        ]
    )
    return sha256(raw.encode("utf-8")).hexdigest()


def _event_detail(alert: dict[str, object], side: Side, quantity: int) -> str:
    return ";".join(
        [
            f"board={alert.get('board_name')}",
            f"board_code={alert.get('board_code')}",
            f"symbol={alert.get('symbol')}",
            f"side={side.value}",
            f"quantity={quantity}",
            f"signal_time={alert.get('time')}",
            f"price={alert.get('price')}",
            f"breadth={alert.get('breadth_pct')}",
            f"board_atr14_pct={alert.get('board_atr14_pct')}",
            f"board_near_threshold_pct={alert.get('board_near_threshold_pct')}",
        ]
    )


def _event_payload(
    alert: dict[str, object],
    side: Side,
    quantity: int,
    status: str,
    message: str,
    signal_id: str,
    *,
    order_id: int | None = None,
) -> dict[str, object]:
    return {
        "id": signal_id,
        "order_id": order_id,
        "symbol": alert.get("symbol"),
        "name": alert.get("name"),
        "board_name": alert.get("board_name"),
        "side": side.value,
        "quantity": quantity,
        "price": alert.get("price"),
        "signal_time": alert.get("time"),
        "status": status,
        "message": message,
        "created_at": datetime.now(SHANGHAI).isoformat(timespec="seconds"),
    }


def _parse_event_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.replace(tzinfo=SHANGHAI) if parsed.tzinfo is None else parsed.astimezone(SHANGHAI)


def _is_market_window(current: datetime) -> bool:
    if current.weekday() >= 5:
        return False
    clock = current.time()
    return time(9, 25) <= clock <= time(11, 35) or time(12, 55) <= clock <= time(15, 5)


def _bot_result_payload(result: BotSendResult) -> dict[str, object]:
    return {
        "configured": result.configured,
        "ok": result.ok,
        "provider": result.provider,
        "status": result.status,
        "message": "sent" if result.ok else result.message[:160],
    }


paper_auto_trader = PaperAutoTrader()
