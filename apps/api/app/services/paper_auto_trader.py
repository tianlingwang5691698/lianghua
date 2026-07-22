from __future__ import annotations

import asyncio
from datetime import datetime, time
from hashlib import sha256
from math import ceil
from threading import Lock
from typing import Callable
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import AuditLogRecord, OrderRecord
from app.services.audit_logger import record_audit_event
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from app.services.paper_settlement import t1_sellable_quantities
from app.services.paper_signal_executor import _load_broker, _risk_context
from app.services.risk_state import get_manual_stop
from packages.broker.paper import PaperBroker
from packages.core.entities import BrokerOrderResult, Order, OrderStatus, Side
from packages.risk.basic import BasicRiskManager, RiskConfig
from packages.research.notification import BotSendResult, send_markdown_to_bot
from packages.sector_tracker.scanner import moving_average


SHANGHAI = ZoneInfo("Asia/Shanghai")
AUTO_AUDIT_ACTIONS = {"paper_auto_trade_executed", "paper_auto_signal_skipped"}
PAPER_AUTO_SOURCES = {"paper_auto_5m", "paper_auto_weekly_15m", "paper_auto_continuation_5m"}
WEEKLY_APPROACH_BARS = 4
FIFTEEN_MINUTE_LEADER_WINDOW_BARS = 4
CONTINUATION_LEADER_SCORE_WEIGHTS = {
    "lead": 25.0,
    "excess_return": 30.0,
    "breakout_volume": 20.0,
    "pullback": 15.0,
    "live_relative_strength": 10.0,
}
CONTINUATION_MIN_LEADER_SCORE = 45.0
CONTINUATION_TOP_STRENGTH_PCT = 20.0
MORNING_RECLAIM_CONFIRM_END = "10:30"
TAIL_RECLAIM_CONFIRM_START = "14:30"
CONTINUATION_ENTRY_CUTOFF = "14:50"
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
        self._mobile_notify_enabled = settings.paper_mobile_notify_enabled
        self._last_mobile_status: str | None = None
        self._last_notified_error: str | None = None
        self._events: list[dict[str, object]] = []
        self._weekly_watch: list[dict[str, object]] = []

    @property
    def enabled(self) -> bool:
        with self._lock:
            return self._enabled

    @property
    def mobile_notifications_enabled(self) -> bool:
        with self._lock:
            return self._mobile_notify_enabled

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

    def set_mobile_notifications(self, enabled: bool) -> dict[str, object]:
        with self._lock:
            self._mobile_notify_enabled = enabled
            self._last_mobile_status = "enabled" if enabled else "disabled_by_user"
        return self.status()

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": self._enabled,
                "state": self._state,
                "period": "5m",
                "entry_periods": ["weekly+15m", "15m+30m+leader+5m"],
                "exit_period": "5m",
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
                "mobile_notify_enabled": self._mobile_notify_enabled,
                "mobile_notify_configured": bool(settings.serverchan_sendkey),
                "last_mobile_status": self._last_mobile_status,
                "weekly_watch": list(self._weekly_watch),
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
                    now=current,
                )
            self._notify_trade_events(events)
            self._set_runtime(
                state="watching",
                last_market_time=str(snapshot.get("quote_time") or "") or None,
                weekly_watch=list(snapshot.get("weekly_watch") or []),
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
        from app.services.sector_quote_cache import sector_quote_cache
        from app.models import PositionRecord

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
        snapshot = store.live_multi_period_snapshot(
            catalog[0],
            periods=["5m", "15m", "30m", "60m", "week"],
            short_ma=77,
            long_ma=99,
            quote_map=sector_quote_cache.quotes(),
        )
        periods = dict(snapshot.get("periods") or {})
        five_minute = dict(periods.get("5m") or {})
        trade_alerts = build_auto_trade_alerts(periods)
        return {
            **five_minute,
            "quote_time": snapshot.get("quote_time") or five_minute.get("quote_time"),
            "source": snapshot.get("source") or five_minute.get("source"),
            "error": snapshot.get("error") or five_minute.get("error"),
            **trade_alerts,
        }

    def _set_runtime(self, **changes: object) -> None:
        with self._lock:
            for key, value in changes.items():
                if key == "events":
                    fresh = list(value or [])
                    self._events = (fresh + self._events)[:20]
                else:
                    setattr(self, f"_{key}", value)

    def _notify_trade_events(self, events: list[dict[str, object]]) -> None:
        if not self.mobile_notifications_enabled:
            return
        for event in events:
            if event.get("status") == "skipped":
                continue
            side = "买入" if event.get("side") == "buy" else "卖出"
            status = "已成交" if event.get("status") == "filled" else "已拒单"
            stock_label = _event_stock_label(event)
            result = self._send_mobile(
                title=f"虚拟盘{side} · {stock_label}",
                markdown="\n".join(
                    [
                        f"### {status}",
                        f"- 板块：{event.get('board_name')}",
                        f"- 股票：{stock_label}",
                        f"- 方向：{side}",
                        f"- 周期：{event.get('period')}",
                        f"- 信号时间：{event.get('signal_time')}",
                        f"- 价格：{event.get('price')}",
                        f"- 触发：{_entry_variant_label(event)}",
                        f"- 龙头分：{event.get('leader_score') or '--'}",
                        f"- 数量：{event.get('quantity')}股",
                        f"- 订单：{event.get('order_id') or '--'}",
                    ]
                ),
                target_id=str(event.get("id") or "paper-auto"),
            )
            self._set_runtime(last_mobile_status=result.status)

    def _notify_runtime_error(self, error: str) -> None:
        if not self.mobile_notifications_enabled:
            return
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
            webhook_url=webhook_url if self.mobile_notifications_enabled else "",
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
    max_positions_per_board: int = 6,
    now: datetime | None = None,
) -> list[dict[str, object]]:
    if not alerts:
        return []
    broker = _load_broker(session)
    risk = BasicRiskManager(config=_auto_risk_config())
    processed = _processed_signal_ids(session, alerts)
    board_by_symbol = _active_board_by_symbol(session, broker)
    current = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
    events: list[dict[str, object]] = []
    for alert in alerts:
        if not _is_execution_period(alert):
            continue
        symbol = str(alert.get("symbol") or "")
        position = broker.positions.get(symbol)
        if alert.get("direction") == "breakdown" and (position is None or position.quantity <= 0):
            continue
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
            current,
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
    now: datetime,
) -> dict[str, object]:
    symbol = str(alert["symbol"])
    direction = str(alert["direction"])
    side = Side.BUY if direction == "breakout" else Side.SELL
    position = broker.positions.get(symbol)
    current_quantity = position.quantity if position is not None else 0
    sellable_quantity = min(
        current_quantity,
        t1_sellable_quantities(session, {symbol}, trade_date=now.date()).get(symbol, 0),
    )
    order_quantity = _target_order_quantity(float(alert["price"]), order_amount) if side == Side.BUY else sellable_quantity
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
    elif side == Side.SELL and sellable_quantity <= 0:
        skip_reason = "t1_not_sellable"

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
    order_source = _paper_auto_source(alert)
    record = save_paper_order_result(
        session,
        result,
        source=order_source,
        reason=f"{_strategy_reason(alert)};{detail}",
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
        result.message or _strategy_reason(alert),
        signal_id,
        order_id=record.id,
    )


def _eligible_alerts(
    alerts: list[dict[str, object]],
    now: datetime,
    *,
    max_age_minutes: int,
) -> list[dict[str, object]]:
    unique: dict[tuple[str, str, str, str], dict[str, object]] = {}
    for alert in alerts:
        if alert.get("entity_type") != "stock" or not _is_execution_period(alert):
            continue
        if alert.get("direction") not in {"breakout", "breakdown"}:
            continue
        if alert.get("direction") == "breakout" and _is_st_stock_name(alert.get("name")):
            continue
        entry_strategy = str(alert.get("entry_strategy") or "")
        is_confirmed_entry = entry_strategy in {"weekly_pullback_15m_start", "higher_timeframe_continuation_5m"}
        if alert.get("direction") == "breakout" and not is_confirmed_entry:
            continue
        if (
            alert.get("direction") == "breakout"
            and entry_strategy == "higher_timeframe_continuation_5m"
            and now.strftime("%H:%M") >= CONTINUATION_ENTRY_CUTOFF
        ):
            continue
        if alert.get("alert_type") != ("confirm" if is_confirmed_entry else "cross"):
            continue
        if not _board_trade_context_matches(alert):
            continue
        event_time = _parse_event_time(str(alert.get("time") or ""))
        if event_time is None:
            continue
        is_state_exit = alert.get("exit_strategy") == "completed_dual_ma_state_5m_15m"
        if is_state_exit:
            evaluation_date = str(alert.get("evaluation_date") or "")
            if evaluation_date != now.date().isoformat():
                continue
        else:
            if event_time.date() != now.date():
                continue
            age_minutes = (now - event_time).total_seconds() / 60
            allowed_age = max(max_age_minutes, 20) if entry_strategy == "weekly_pullback_15m_start" else max_age_minutes
            if age_minutes < 0 or age_minutes > allowed_age:
                continue
        key = (
            str(alert["symbol"]),
            str(alert["direction"]),
            str(alert["time"]),
            str(alert.get("evaluation_date") or ""),
        )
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
            str(row.get("board_code")),
            -float(row.get("leader_score") or 0),
            str(row.get("time")),
            -float(row.get("change_pct") or 0),
            str(row.get("symbol")),
        ),
    )
    return ordered


def build_auto_trade_alerts(periods: dict[str, object]) -> dict[str, object]:
    five_minute = dict(periods.get("5m") or {})
    weekly_prealerts = _weekly_pullback_15m_prealerts(
        dict(periods.get("week") or {}),
        dict(periods.get("15m") or {}),
    )
    weekly_entries = _weekly_pullback_15m_alerts(
        dict(periods.get("week") or {}),
        dict(periods.get("15m") or {}),
    )
    continuation_prealerts = _continuation_5m_prealerts(
        five_minute,
        dict(periods.get("15m") or {}),
        dict(periods.get("30m") or {}),
    )
    continuation_entries = _continuation_5m_alerts(
        five_minute,
        dict(periods.get("15m") or {}),
        dict(periods.get("30m") or {}),
        dict(periods.get("60m") or {}),
    )
    five_minute_exits = _completed_dual_ma_exit_alerts(
        five_minute,
        dict(periods.get("15m") or {}),
    )
    return {
        "weekly_watch": _weekly_pullback_watchlist(dict(periods.get("week") or {})),
        "alerts": [
            *five_minute_exits,
            *continuation_entries,
            *weekly_entries,
            *continuation_prealerts,
            *weekly_prealerts,
        ],
    }


def _completed_dual_ma_exit_alerts(
    five_snapshot: dict[str, object],
    fifteen_snapshot: dict[str, object],
) -> list[dict[str, object]]:
    alerts: list[dict[str, object]] = []
    fifteen_boards = dict(fifteen_snapshot.get("boards") or {})
    for board_code, raw_board in dict(five_snapshot.get("boards") or {}).items():
        board = dict(raw_board or {})
        fifteen_board = dict(fifteen_boards.get(board_code) or {})
        fifteen_by_symbol = {
            str(row.get("symbol") or ""): dict(row)
            for row in list(fifteen_board.get("members") or [])
        }
        for raw_member in list(board.get("members") or []):
            member = dict(raw_member or {})
            if member.get("completed_ma_state") != "below_both" or member.get("ma_state") != "below_both":
                continue
            symbol = str(member.get("symbol") or "")
            fifteen_member = fifteen_by_symbol.get(symbol) or {}
            if (
                fifteen_member.get("completed_ma_state") != "below_both"
                or fifteen_member.get("ma_state") != "below_both"
            ):
                continue
            event_time = str(member.get("completed_latest_at") or "")
            fifteen_event_time = str(fifteen_member.get("completed_latest_at") or "")
            price = member.get("latest") or member.get("completed_latest_close")
            evaluation_time = _parse_event_time(
                str(board.get("quote_time") or five_snapshot.get("quote_time") or "")
            )
            evaluation_date = (
                evaluation_time.date().isoformat()
                if evaluation_time is not None
                else datetime.now(SHANGHAI).date().isoformat()
            )
            if (
                not event_time
                or not fifteen_event_time
                or not isinstance(price, (int, float))
                or isinstance(price, bool)
                or float(price) <= 0
            ):
                continue
            short_value = member.get("completed_short_ma")
            long_value = member.get("completed_long_ma")
            values = [
                (77, float(short_value))
                if isinstance(short_value, (int, float)) and not isinstance(short_value, bool)
                else None,
                (99, float(long_value))
                if isinstance(long_value, (int, float)) and not isinstance(long_value, bool)
                else None,
            ]
            valid_values = [row for row in values if row is not None]
            trigger_window, trigger_value = min(valid_values, key=lambda row: row[1]) if valid_values else (77, None)
            alerts.append(
                {
                    "id": f"{board_code}|{symbol}|5m|stock|cross|breakdown|MA77+MA99|{event_time}",
                    "alert_type": "cross",
                    "entity_type": "stock",
                    "board_code": board_code,
                    "board_name": board.get("name") or board_code,
                    "symbol": symbol,
                    "name": member.get("name") or symbol,
                    "period": "5m",
                    "direction": "breakdown",
                    "ma_window": trigger_window,
                    "ma_value": trigger_value,
                    "price": float(price),
                    "time": event_time,
                    "completed_bar": True,
                    "completed_ma_state": "below_both",
                    "completed_short_ma": short_value,
                    "completed_long_ma": long_value,
                    "live_ma_state": "below_both",
                    "evaluation_date": evaluation_date,
                    "fifteen_minute_completed_bar": True,
                    "fifteen_minute_completed_at": fifteen_event_time,
                    "fifteen_minute_completed_ma_state": "below_both",
                    "fifteen_minute_completed_short_ma": fifteen_member.get("completed_short_ma"),
                    "fifteen_minute_completed_long_ma": fifteen_member.get("completed_long_ma"),
                    "fifteen_minute_live_ma_state": "below_both",
                    "exit_strategy": "completed_dual_ma_state_5m_15m",
                }
            )
    return alerts


def _is_execution_period(alert: dict[str, object]) -> bool:
    direction = alert.get("direction")
    period = alert.get("period")
    if direction == "breakdown":
        return (
            period == "5m"
            and alert.get("exit_strategy") == "completed_dual_ma_state_5m_15m"
            and alert.get("completed_bar") is True
            and alert.get("completed_ma_state") == "below_both"
            and alert.get("live_ma_state") == "below_both"
            and alert.get("fifteen_minute_completed_bar") is True
            and alert.get("fifteen_minute_completed_ma_state") == "below_both"
            and alert.get("fifteen_minute_live_ma_state") == "below_both"
        )
    if direction != "breakout":
        return False
    return period == "5m" or (
        period == "15m" and alert.get("entry_strategy") == "weekly_pullback_15m_start"
    )


def _board_trade_context_matches(alert: dict[str, object]) -> bool:
    if alert.get("exit_strategy") == "completed_dual_ma_state_5m_15m":
        return True
    if alert.get("entry_strategy") == "weekly_pullback_15m_start":
        return alert.get("weekly_setup_ok") is True and alert.get("board_15m_approaching") is True
    if alert.get("entry_strategy") == "higher_timeframe_continuation_5m":
        return alert.get("continuation_context_ok") is True and alert.get("five_minute_confirmed") is True
    direction = str(alert.get("direction") or "")
    expected_trend = "up" if direction == "breakout" else "down"
    if alert.get("board_trend") != expected_trend:
        return False
    if alert.get("board_near_ma") is True:
        return True
    distance = alert.get("board_distance_pct")
    if isinstance(distance, bool) or not isinstance(distance, (int, float)):
        return False
    return float(distance) >= 0 if direction == "breakout" else float(distance) <= 0


def _target_order_quantity(price: float, order_amount: float) -> int:
    if price <= 0 or order_amount <= 0:
        return 0
    return max(0, int(order_amount // (price * 100)) * 100)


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
                OrderRecord.source.in_(PAPER_AUTO_SOURCES),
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
            str(alert.get("period")),
            str(alert.get("entry_strategy") or alert.get("exit_strategy") or "five_minute_cross"),
            str(alert.get("evaluation_date") or ""),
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
            f"name={str(alert.get('name') or '').replace(';', '')}",
            f"side={side.value}",
            f"quantity={quantity}",
            f"period={alert.get('period')}",
            f"ma_window={alert.get('ma_window')}",
            f"ma_value={alert.get('ma_value')}",
            f"signal_time={alert.get('time')}",
            f"price={alert.get('price')}",
            f"breadth={alert.get('breadth_pct')}",
            f"board_atr14_pct={alert.get('board_atr14_pct')}",
            f"board_near_threshold_pct={alert.get('board_near_threshold_pct')}",
            f"entry_strategy={alert.get('entry_strategy') or 'five_minute_cross'}",
            f"exit_strategy={alert.get('exit_strategy')}",
            f"completed_ma_state={alert.get('completed_ma_state')}",
            f"completed_short_ma={alert.get('completed_short_ma')}",
            f"completed_long_ma={alert.get('completed_long_ma')}",
            f"live_ma_state={alert.get('live_ma_state')}",
            f"evaluation_date={alert.get('evaluation_date')}",
            f"fifteen_minute_completed_at={alert.get('fifteen_minute_completed_at')}",
            f"fifteen_minute_completed_ma_state={alert.get('fifteen_minute_completed_ma_state')}",
            f"fifteen_minute_completed_short_ma={alert.get('fifteen_minute_completed_short_ma')}",
            f"fifteen_minute_completed_long_ma={alert.get('fifteen_minute_completed_long_ma')}",
            f"fifteen_minute_live_ma_state={alert.get('fifteen_minute_live_ma_state')}",
            f"weekly_ma_window={alert.get('weekly_ma_window')}",
            f"weekly_distance_pct={alert.get('weekly_distance_pct')}",
            f"board_15m_approach_ma={alert.get('board_15m_approach_ma')}",
            f"board_15m_distance_pct={alert.get('board_15m_distance_pct')}",
            f"higher_timeframe_periods={','.join(alert.get('higher_timeframe_periods') or [])}",
            f"five_minute_distance_pct={alert.get('five_minute_distance_pct')}",
            f"entry_variant={alert.get('entry_variant')}",
            f"strength_rank={alert.get('strength_rank')}",
            f"strength_total={alert.get('strength_total')}",
            f"strength_top_pct={alert.get('strength_top_pct')}",
            f"leader_score={alert.get('leader_score')}",
            f"leader_rank={alert.get('leader_rank')}",
            f"leader_breakout_at={alert.get('leader_breakout_at')}",
            f"leader_lead_bars={alert.get('leader_lead_bars')}",
            f"leader_excess_return_pct={alert.get('leader_excess_return_pct')}",
            f"leader_breakout_volume_ratio={alert.get('leader_breakout_volume_ratio')}",
            f"live_relative_strength_pct={alert.get('live_relative_strength_pct')}",
            f"board_15m_below_both_pct={alert.get('board_15m_below_both_pct')}",
            f"board_30m_below_both_pct={alert.get('board_30m_below_both_pct')}",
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
        "board_code": alert.get("board_code"),
        "board_name": alert.get("board_name"),
        "period": alert.get("period"),
        "ma_window": alert.get("ma_window"),
        "side": side.value,
        "quantity": quantity,
        "price": alert.get("price"),
        "signal_time": alert.get("time"),
        "entry_strategy": alert.get("entry_strategy"),
        "entry_variant": alert.get("entry_variant"),
        "strength_rank": alert.get("strength_rank"),
        "strength_total": alert.get("strength_total"),
        "leader_score": alert.get("leader_score"),
        "leader_rank": alert.get("leader_rank"),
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


def _event_stock_label(event: dict[str, object]) -> str:
    symbol = str(event.get("symbol") or "")
    name = str(event.get("name") or "").strip()
    return f"{name}（{symbol}）" if name and name != symbol else symbol


def _entry_variant_label(event: dict[str, object]) -> str:
    label = {
        "opening_continuation_5m": "早盘放量突破首根5分钟高点",
        "leader_retest_5m": "双线上方回踩再启动",
        "ma_reclaim_5m": "跌破后重新上穿确认",
    }.get(str(event.get("entry_variant") or ""))
    if label:
        return label
    if event.get("entry_strategy") == "weekly_pullback_15m_start":
        return "周线回调+15分钟率先启动"
    return "5分钟收盘跌破MA77/MA99" if event.get("side") == "sell" else "策略确认"


def _paper_auto_source(alert: dict[str, object]) -> str:
    if alert.get("entry_strategy") == "weekly_pullback_15m_start":
        return "paper_auto_weekly_15m"
    if alert.get("entry_strategy") == "higher_timeframe_continuation_5m":
        return "paper_auto_continuation_5m"
    return "paper_auto_5m"


def _strategy_reason(alert: dict[str, object]) -> str:
    if alert.get("entry_strategy") == "weekly_pullback_15m_start":
        return "sector_weekly_pullback_15m"
    if alert.get("entry_strategy") == "higher_timeframe_continuation_5m":
        return "sector_higher_timeframe_continuation_5m"
    return "sector_ma77_99"


def _continuation_5m_alerts(
    five_snapshot: dict[str, object],
    fifteen_snapshot: dict[str, object],
    thirty_snapshot: dict[str, object],
    sixty_snapshot: dict[str, object],
) -> list[dict[str, object]]:
    five_boards = dict(five_snapshot.get("boards") or {})
    fifteen_boards = dict(fifteen_snapshot.get("boards") or {})
    thirty_boards = dict(thirty_snapshot.get("boards") or {})
    sixty_boards = dict(sixty_snapshot.get("boards") or {})
    candidates: list[dict[str, object]] = []
    for board_code, raw_five_board in five_boards.items():
        five_board = dict(raw_five_board)
        threshold = min(3.5, max(1.5, float(five_board.get("board_near_threshold_pct") or 1.5)))
        fifteen_board = dict(fifteen_boards.get(board_code) or {})
        thirty_board = dict(thirty_boards.get(board_code) or {})
        sixty_board = dict(sixty_boards.get(board_code) or {})
        fifteen_members = _members_by_symbol(fifteen_board)
        thirty_members = _members_by_symbol(thirty_board)
        sixty_members = _members_by_symbol(sixty_board)
        fifteen_below_pct = _below_both_member_pct(fifteen_members)
        thirty_below_pct = _below_both_member_pct(thirty_members)
        board_breadth_ok = bool(
            fifteen_below_pct is not None
            and thirty_below_pct is not None
            and fifteen_below_pct < 50.0
            and thirty_below_pct < 50.0
        )
        if not board_breadth_ok:
            continue
        board_change_pct = _average_member_change_pct(five_board)
        strength_ranks = _member_strength_ranks(five_board)
        for raw_member in list(five_board.get("members") or []):
            member = dict(raw_member)
            if _is_st_stock_name(member.get("name")):
                continue
            symbol = str(member.get("symbol") or "")
            fifteen_member = fifteen_members.get(symbol, {})
            thirty_member = thirty_members.get(symbol, {})
            if (
                fifteen_member.get("completed_ma_state") != "above_both"
                or thirty_member.get("completed_ma_state") != "above_both"
            ):
                continue
            setup = _five_minute_entry_setup(member, threshold=threshold)
            if setup is None:
                continue
            if member.get("latest") is None:
                continue
            strength = strength_ranks.get(symbol)
            if strength is None or int(strength["rank"]) > int(strength["top_count"]):
                continue
            score = _continuation_leader_score(
                fifteen_member,
                breakout_distance_pct=float(setup.get("distance_pct") or 0),
                member_change_pct=_optional_number(member.get("change_pct")),
                board_change_pct=board_change_pct,
                setup_quality_points=_optional_number(setup.get("quality_points")),
            )
            if float(score["leader_score"]) < CONTINUATION_MIN_LEADER_SCORE:
                continue
            reference_periods = [
                period
                for period, row in (("60m", sixty_members.get(symbol, {})),)
                if row.get("completed_ma_state") == "above_both"
            ]
            confirmation_time = str(setup["confirmed_at"])
            candidates.append(
                {
                    "id": f"{board_code}|{symbol}|{setup['variant']}|{confirmation_time}",
                    "alert_type": "confirm",
                    "entity_type": "stock",
                    "entry_strategy": "higher_timeframe_continuation_5m",
                    "board_code": board_code,
                    "board_name": five_board.get("name") or board_code,
                    "symbol": symbol,
                    "name": member.get("name") or symbol,
                    "period": "5m",
                    "direction": "breakout",
                    "entry_variant": setup["variant"],
                    "ma_window": setup["ma_window"],
                    "ma_value": setup["ma_value"],
                    "time": confirmation_time,
                    "price": setup.get("price") or member.get("latest"),
                    "change_pct": member.get("change_pct"),
                    "higher_timeframe_periods": ["15m", "30m"],
                    "reference_periods": reference_periods,
                    "continuation_context_ok": True,
                    "board_15m_below_both_pct": fifteen_below_pct,
                    "board_30m_below_both_pct": thirty_below_pct,
                    "five_minute_confirmed": True,
                    "five_minute_distance_pct": setup["distance_pct"],
                    "five_minute_setup": setup,
                    "strength_rank": strength["rank"],
                    "strength_total": strength["total"],
                    "strength_top_pct": CONTINUATION_TOP_STRENGTH_PCT,
                    "board_near_threshold_pct": round(threshold, 3),
                    **score,
                }
            )
    candidates.sort(
        key=lambda row: (
            str(row.get("board_code") or ""),
            -float(row.get("leader_score") or 0),
            str(row.get("time") or ""),
            -float(row.get("change_pct") or 0),
            str(row.get("symbol") or ""),
        )
    )
    board_ranks: dict[str, int] = {}
    for row in candidates:
        board_code = str(row.get("board_code") or "")
        board_ranks[board_code] = board_ranks.get(board_code, 0) + 1
        row["leader_rank"] = board_ranks[board_code]
    return candidates


def _continuation_5m_prealerts(
    five_snapshot: dict[str, object],
    fifteen_snapshot: dict[str, object],
    thirty_snapshot: dict[str, object],
) -> list[dict[str, object]]:
    five_boards = dict(five_snapshot.get("boards") or {})
    fifteen_boards = dict(fifteen_snapshot.get("boards") or {})
    thirty_boards = dict(thirty_snapshot.get("boards") or {})
    candidates: list[dict[str, object]] = []
    for board_code, raw_five_board in five_boards.items():
        five_board = dict(raw_five_board)
        fifteen_members = _members_by_symbol(dict(fifteen_boards.get(board_code) or {}))
        thirty_members = _members_by_symbol(dict(thirty_boards.get(board_code) or {}))
        fifteen_below_pct = _below_both_member_pct(fifteen_members)
        thirty_below_pct = _below_both_member_pct(thirty_members)
        if (
            fifteen_below_pct is None
            or thirty_below_pct is None
            or fifteen_below_pct >= 50.0
            or thirty_below_pct >= 50.0
        ):
            continue
        five_members = _members_by_symbol(five_board)
        strength_ranks = _member_strength_ranks(five_board)
        board_change_pct = _average_member_change_pct(five_board)
        for raw_alert in list(five_board.get("alerts") or []):
            alert = dict(raw_alert)
            if (
                alert.get("entity_type") != "stock"
                or alert.get("alert_type") != "near"
                or alert.get("direction") != "breakout"
            ):
                continue
            symbol = str(alert.get("symbol") or "")
            member = five_members.get(symbol, {})
            if _is_st_stock_name(member.get("name") or alert.get("name")):
                continue
            if (
                fifteen_members.get(symbol, {}).get("completed_ma_state") != "above_both"
                or thirty_members.get(symbol, {}).get("completed_ma_state") != "above_both"
            ):
                continue
            strength = strength_ranks.get(symbol)
            if strength is None or int(strength["rank"]) > int(strength["top_count"]):
                continue
            score = _continuation_leader_score(
                fifteen_members[symbol],
                breakout_distance_pct=float(alert.get("distance_pct") or 0),
                member_change_pct=_optional_number(member.get("change_pct")),
                board_change_pct=board_change_pct,
            )
            if float(score["leader_score"]) < CONTINUATION_MIN_LEADER_SCORE:
                continue
            candidates.append(
                {
                    **alert,
                    "id": f"{board_code}|{symbol}|continuation_near|MA{alert.get('ma_window')}|{alert.get('time')}",
                    "entry_strategy": "higher_timeframe_continuation_5m",
                    "strategy_stage": "near",
                    "continuation_context_ok": True,
                    "board_15m_below_both_pct": fifteen_below_pct,
                    "board_30m_below_both_pct": thirty_below_pct,
                    "strength_rank": strength["rank"],
                    "strength_total": strength["total"],
                    **score,
                }
            )
    return _rank_and_limit_prealerts(candidates)


def _members_by_symbol(board: dict[str, object]) -> dict[str, dict[str, object]]:
    return {
        str(row.get("symbol") or ""): dict(row)
        for row in list(board.get("members") or [])
    }


def _average_member_change_pct(board: dict[str, object]) -> float:
    values = [
        value
        for row in list(board.get("members") or [])
        if (value := _optional_number(dict(row).get("change_pct"))) is not None
    ]
    return sum(values) / len(values) if values else 0.0


def _member_strength_ranks(board: dict[str, object]) -> dict[str, dict[str, int]]:
    rows = [
        (str(row.get("symbol") or ""), value)
        for raw in list(board.get("members") or [])
        if (row := dict(raw))
        and (value := _optional_number(row.get("change_pct"))) is not None
    ]
    rows.sort(key=lambda item: (-item[1], item[0]))
    total = len(rows)
    top_count = max(1, ceil(total * CONTINUATION_TOP_STRENGTH_PCT / 100)) if total else 0
    return {
        symbol: {"rank": index, "total": total, "top_count": top_count}
        for index, (symbol, _) in enumerate(rows, start=1)
    }


def _five_minute_entry_setup(
    member: dict[str, object],
    *,
    threshold: float,
) -> dict[str, object] | None:
    setups = dict(member.get("five_minute_entry_setups") or {})
    for key in ("opening_continuation", "retest"):
        setup = dict(setups.get(key) or {})
        if setup and _entry_clock(str(setup.get("confirmed_at") or "")) < CONTINUATION_ENTRY_CUTOFF:
            return setup
    if member.get("completed_ma_state") != "above_both":
        return None
    breakout = _recent_confirmed_breakout(
        member,
        list(member.get("completed_times") or []),
        max_age_bars=2,
        confirmation_bars_resolver=_ma_reclaim_confirmation_bars,
    )
    if breakout is None or float(breakout.get("distance_pct") or 0) > threshold:
        return None
    return {
        **breakout,
        "variant": "ma_reclaim_5m",
        "quality_points": max(
            0.0,
            CONTINUATION_LEADER_SCORE_WEIGHTS["pullback"]
            * (1 - abs(float(breakout.get("distance_pct") or 0)) / 1.5),
        ),
    }


def _ma_reclaim_confirmation_bars(cross_at: str) -> int | None:
    clock = _entry_clock(cross_at)
    if clock >= CONTINUATION_ENTRY_CUTOFF:
        return None
    if clock >= TAIL_RECLAIM_CONFIRM_START:
        return 0
    if clock <= MORNING_RECLAIM_CONFIRM_END:
        return 2
    return 1


def _entry_clock(value: str) -> str:
    return value[11:16] if len(value) >= 16 else "99:99"


def _below_both_member_pct(members: dict[str, dict[str, object]]) -> float | None:
    states = [
        str(row.get("completed_ma_state") or "")
        for row in members.values()
        if str(row.get("completed_ma_state") or "") in {"above_both", "below_both", "mixed"}
    ]
    if not states:
        return None
    return round(sum(state == "below_both" for state in states) / len(states) * 100, 1)


def _optional_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _is_st_stock_name(value: object) -> bool:
    name = str(value or "").upper().replace(" ", "")
    return name.startswith(("ST", "*ST", "S*ST"))


def _continuation_leader_score(
    fifteen_member: dict[str, object],
    *,
    breakout_distance_pct: float,
    member_change_pct: float | None,
    board_change_pct: float,
    setup_quality_points: float | None = None,
) -> dict[str, object]:
    lead_bars = max(0, int(fifteen_member.get("leader_lead_bars") or 0))
    excess_return = float(fifteen_member.get("leader_excess_return_pct") or 0)
    breakout_volume_ratio = max(0.0, float(fifteen_member.get("leader_breakout_volume_ratio") or 0))
    live_relative_strength = (member_change_pct - board_change_pct) if member_change_pct is not None else 0.0
    parts = {
        "lead": min(CONTINUATION_LEADER_SCORE_WEIGHTS["lead"], lead_bars / 16 * CONTINUATION_LEADER_SCORE_WEIGHTS["lead"]),
        "excess_return": min(CONTINUATION_LEADER_SCORE_WEIGHTS["excess_return"], max(0.0, excess_return) / 3 * CONTINUATION_LEADER_SCORE_WEIGHTS["excess_return"]),
        "breakout_volume": min(CONTINUATION_LEADER_SCORE_WEIGHTS["breakout_volume"], breakout_volume_ratio / 4 * CONTINUATION_LEADER_SCORE_WEIGHTS["breakout_volume"]),
        "pullback": (
            min(CONTINUATION_LEADER_SCORE_WEIGHTS["pullback"], max(0.0, setup_quality_points))
            if setup_quality_points is not None
            else max(0.0, CONTINUATION_LEADER_SCORE_WEIGHTS["pullback"] * (1 - abs(breakout_distance_pct) / 1.5))
        ),
        "live_relative_strength": min(CONTINUATION_LEADER_SCORE_WEIGHTS["live_relative_strength"], max(0.0, live_relative_strength) / 2 * CONTINUATION_LEADER_SCORE_WEIGHTS["live_relative_strength"]),
    }
    return {
        "leader_score": round(sum(parts.values()), 1),
        "leader_score_parts": {key: round(value, 1) for key, value in parts.items()},
        "leader_breakout_at": fifteen_member.get("leader_breakout_at"),
        "leader_lead_bars": lead_bars,
        "leader_excess_return_pct": round(excess_return, 3),
        "leader_breakout_volume_ratio": round(breakout_volume_ratio, 2),
        "live_relative_strength_pct": round(live_relative_strength, 3),
    }


def _weekly_pullback_15m_alerts(
    weekly_snapshot: dict[str, object],
    fifteen_snapshot: dict[str, object],
) -> list[dict[str, object]]:
    weekly_boards = dict(weekly_snapshot.get("boards") or {})
    fifteen_boards = dict(fifteen_snapshot.get("boards") or {})
    candidates: list[dict[str, object]] = []
    for board_code, weekly_board in weekly_boards.items():
        fifteen_board = dict(fifteen_boards.get(board_code) or {})
        if not fifteen_board:
            continue
        weekly_setup = _weekly_pullback_setup(dict(weekly_board), short_ma=77, long_ma=99)
        if not weekly_setup.get("ok"):
            continue
        board_approach = _board_15m_approach(
            dict(fifteen_board.get("board") or {}),
            float(fifteen_board.get("board_near_threshold_pct") or 1.5),
        )
        if board_approach is None:
            continue
        for member in list(fifteen_board.get("members") or []):
            row = dict(member)
            if _is_st_stock_name(row.get("name")):
                continue
            member_start = _recent_confirmed_breakout(
                row,
                list(row.get("completed_times") or []),
                max_age_bars=FIFTEEN_MINUTE_LEADER_WINDOW_BARS,
            )
            if member_start is None:
                continue
            signal_time = str(member_start["confirmed_at"])
            candidates.append(
                {
                    "id": f"{board_code}|{row.get('symbol')}|weekly_pullback_15m|{signal_time}",
                    "alert_type": "confirm",
                    "entity_type": "stock",
                    "entry_strategy": "weekly_pullback_15m_start",
                    "board_code": board_code,
                    "board_name": weekly_board.get("name") or fifteen_board.get("name"),
                    "symbol": row.get("symbol"),
                    "name": row.get("name") or row.get("symbol"),
                    "period": "15m",
                    "direction": "breakout",
                    "ma_window": member_start["ma_window"],
                    "ma_value": member_start["ma_value"],
                    "time": signal_time,
                    "price": row.get("latest"),
                    "change_pct": row.get("change_pct"),
                    "weekly_setup_ok": True,
                    "weekly_ma_window": weekly_setup["ma_window"],
                    "weekly_distance_pct": weekly_setup["distance_pct"],
                    "weekly_approach_weeks": WEEKLY_APPROACH_BARS,
                    "board_15m_approaching": True,
                    "board_15m_approach_ma": board_approach["ma_window"],
                    "board_15m_distance_pct": board_approach["distance_pct"],
                    "board_near_threshold_pct": board_approach["threshold_pct"],
                }
            )
    candidates.sort(
        key=lambda row: (
            abs(float(row.get("board_15m_distance_pct") or 0)),
            str(row.get("time") or ""),
            -float(row.get("change_pct") or 0),
            str(row.get("symbol") or ""),
        )
    )
    return candidates


def _weekly_pullback_15m_prealerts(
    weekly_snapshot: dict[str, object],
    fifteen_snapshot: dict[str, object],
) -> list[dict[str, object]]:
    weekly_boards = dict(weekly_snapshot.get("boards") or {})
    fifteen_boards = dict(fifteen_snapshot.get("boards") or {})
    candidates: list[dict[str, object]] = []
    for board_code, raw_weekly_board in weekly_boards.items():
        weekly_board = dict(raw_weekly_board)
        fifteen_board = dict(fifteen_boards.get(board_code) or {})
        if not fifteen_board:
            continue
        weekly_setup = _weekly_pullback_setup(weekly_board, short_ma=77, long_ma=99)
        board_approach = _board_15m_approach(
            dict(fifteen_board.get("board") or {}),
            float(fifteen_board.get("board_near_threshold_pct") or 1.5),
        )
        if not weekly_setup.get("ok") or board_approach is None:
            continue
        for raw_alert in list(fifteen_board.get("alerts") or []):
            alert = dict(raw_alert)
            if (
                alert.get("entity_type") != "stock"
                or alert.get("alert_type") != "near"
                or alert.get("direction") != "breakout"
                or _is_st_stock_name(alert.get("name"))
            ):
                continue
            candidates.append(
                {
                    **alert,
                    "id": f"{board_code}|{alert.get('symbol')}|weekly_near|MA{alert.get('ma_window')}|{alert.get('time')}",
                    "entry_strategy": "weekly_pullback_15m_start",
                    "strategy_stage": "near",
                    "weekly_setup_ok": True,
                    "weekly_ma_window": weekly_setup["ma_window"],
                    "weekly_distance_pct": weekly_setup["distance_pct"],
                    "board_15m_approaching": True,
                    "board_15m_approach_ma": board_approach["ma_window"],
                    "board_15m_distance_pct": board_approach["distance_pct"],
                    "board_near_threshold_pct": board_approach["threshold_pct"],
                }
            )
    return _rank_and_limit_prealerts(candidates)


def _rank_and_limit_prealerts(rows: list[dict[str, object]], limit_per_board: int = 3) -> list[dict[str, object]]:
    rows.sort(
        key=lambda row: (
            str(row.get("board_code") or ""),
            -float(row.get("leader_score") or 0),
            abs(float(row.get("distance_pct") or 0)),
            -float(row.get("change_pct") or 0),
            str(row.get("symbol") or ""),
        )
    )
    counts: dict[str, int] = {}
    output: list[dict[str, object]] = []
    for row in rows:
        board_code = str(row.get("board_code") or "")
        rank = counts.get(board_code, 0) + 1
        counts[board_code] = rank
        if rank > limit_per_board:
            continue
        row["leader_rank"] = rank
        output.append(row)
    return output


def _board_15m_approach(scan: dict[str, object], threshold_pct: float) -> dict[str, object] | None:
    threshold = min(3.5, max(1.5, threshold_pct))
    matches: list[dict[str, object]] = []
    for raw_level in dict(scan.get("ma_crosses") or {}).values():
        level = dict(raw_level)
        distance = level.get("distance_pct")
        if isinstance(distance, bool) or not isinstance(distance, (int, float)):
            continue
        signed_distance = float(distance)
        if not (-threshold <= signed_distance < 0):
            continue
        if level.get("approaching_now") is not True or level.get("approach_direction") != "breakout":
            continue
        matches.append(
            {
                "ma_window": int(level.get("window") or 0),
                "ma_value": level.get("current_ma"),
                "distance_pct": round(signed_distance, 3),
                "threshold_pct": round(threshold, 3),
            }
        )
    return min(matches, key=lambda row: abs(float(row["distance_pct"]))) if matches else None


def _weekly_pullback_watchlist(weekly_snapshot: dict[str, object]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for board_code, raw_board in dict(weekly_snapshot.get("boards") or {}).items():
        board = dict(raw_board)
        setup = _weekly_pullback_setup(board, short_ma=77, long_ma=99)
        if not setup.get("ok"):
            continue
        rows.append(
            {
                "board_code": board_code,
                "board_name": board.get("name") or board_code,
                "ma_window": setup["ma_window"],
                "distance_pct": setup["distance_pct"],
                "threshold_pct": setup["threshold_pct"],
            }
        )
    rows.sort(key=lambda row: (abs(float(row["distance_pct"])), str(row["board_name"])))
    return rows


def _weekly_pullback_setup(board: dict[str, object], short_ma: int, long_ma: int) -> dict[str, object]:
    bars = [dict(row) for row in list(board.get("board_bars") or [])]
    if len(bars) < long_ma + WEEKLY_APPROACH_BARS:
        return {"ok": False}
    closes = [float(row["close"]) for row in bars]
    short_values = moving_average(closes, short_ma)
    long_values = moving_average(closes, long_ma)
    short_value = float(short_values[-1] or 0)
    long_value = float(long_values[-1] or 0)
    if short_value <= 0 or long_value <= 0:
        return {"ok": False}
    approach_indices = list(range(len(bars) - WEEKLY_APPROACH_BARS - 1, len(bars) - 1))
    prior_above_both = all(
        short_values[index] is not None
        and long_values[index] is not None
        and closes[index] > float(short_values[index])
        and closes[index] > float(long_values[index])
        for index in approach_indices
    )
    prior_distances = [
        min(
            (closes[index] / float(short_values[index]) - 1) * 100,
            (closes[index] / float(long_values[index]) - 1) * 100,
        )
        for index in approach_indices
    ]
    shrinking_steps = sum(
        1 for previous, current in zip(prior_distances, prior_distances[1:]) if current < previous
    )
    approaching = (
        prior_distances[-1] < prior_distances[0]
        and shrinking_steps >= max(2, len(prior_distances) - 2)
    )
    threshold = float(board.get("board_near_threshold_pct") or 1.5)
    threshold = min(3.5, max(1.5, threshold))
    latest = bars[-1]
    close = float(latest["close"])
    low = float(latest.get("low") or close)
    levels = {short_ma: short_value, long_ma: long_value}
    close_distances = {window: (close / value - 1) * 100 for window, value in levels.items()}
    low_distances = {window: (low / value - 1) * 100 for window, value in levels.items()}
    touch_distances = {
        window: min((close_distances[window], low_distances[window]), key=abs)
        for window in levels
    }
    target_window = min(touch_distances, key=lambda window: abs(touch_distances[window]))
    target_value = levels[target_window]
    touched = low <= target_value * (1 + threshold / 100) and close >= target_value * (1 - threshold / 100)
    not_failed = close >= min(short_value, long_value) * (1 - threshold / 100)
    return {
        "ok": bool(prior_above_both and approaching and touched and not_failed),
        "ma_window": target_window,
        "ma_value": round(target_value, 4),
        "distance_pct": round(touch_distances[target_window], 3),
        "threshold_pct": round(threshold, 3),
        "prior_above_both": prior_above_both,
        "approaching": approaching,
        "approach_distances_pct": [round(value, 3) for value in prior_distances],
        "not_failed": not_failed,
    }


def _recent_confirmed_breakout(
    scan: dict[str, object],
    completed_times: list[object],
    *,
    max_age_bars: int,
    confirmation_bars_resolver: Callable[[str], int | None] | None = None,
) -> dict[str, object] | None:
    times = [str(value) for value in completed_times]
    if not times:
        return None
    matches: list[dict[str, object]] = []
    for raw_level in dict(scan.get("ma_crosses") or {}).values():
        level = dict(raw_level)
        cross_at = str(level.get("last_breakout_at") or "")
        if not level.get("last_breakout_confirmed") or cross_at not in times:
            continue
        cross_index = times.index(cross_at)
        confirmation_bars = confirmation_bars_resolver(cross_at) if confirmation_bars_resolver else 1
        if confirmation_bars is None:
            continue
        confirmation_index = cross_index + confirmation_bars
        if confirmation_index >= len(times):
            continue
        if len(times) - 1 - confirmation_index > max_age_bars:
            continue
        distance = level.get("distance_pct")
        if isinstance(distance, bool) or not isinstance(distance, (int, float)) or float(distance) < 0:
            continue
        breakdown_at = str(level.get("last_breakdown_at") or "")
        if breakdown_at and breakdown_at > cross_at:
            continue
        matches.append(
            {
                "ma_window": int(level.get("window") or 0),
                "ma_value": level.get("current_ma"),
                "cross_at": cross_at,
                "confirmed_at": times[confirmation_index],
                "confirmation_bars": confirmation_bars,
                "distance_pct": round(float(distance), 3),
            }
        )
    return min(matches, key=lambda row: (str(row["confirmed_at"]), int(row["ma_window"]))) if matches else None


paper_auto_trader = PaperAutoTrader()
