from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import AuditLogRecord, Base, FillRecord, OrderRecord, PositionRecord
from app.services.paper_auto_trader import _bot_result_payload, _eligible_alerts, execute_auto_alerts
from packages.research.notification import BotSendResult


SHANGHAI = ZoneInfo("Asia/Shanghai")


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return Session(engine)


def alert(
    symbol: str,
    direction: str,
    signal_time: str,
    *,
    board: str = "GLBANK",
    context_ok: bool = True,
) -> dict[str, object]:
    return {
        "id": f"{board}|{symbol}|{direction}|{signal_time}",
        "alert_type": "cross",
        "entity_type": "stock",
        "board_code": board,
        "board_name": "银行",
        "symbol": symbol,
        "name": symbol,
        "period": "5m",
        "direction": direction,
        "trend_confirmed": True,
        "board_context_ok": context_ok,
        "breadth_pct": 70.0,
        "time": signal_time,
        "price": 10.0,
    }


def test_eligible_alerts_keep_all_valid_stocks() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = _eligible_alerts(
        [
            alert("600001.SH", "breakout", "2026-07-20 10:05"),
            alert("600002.SH", "breakout", "2026-07-20 10:05"),
            alert("600003.SH", "breakout", "2026-07-20 09:30"),
            alert("600004.SH", "breakout", "2026-07-20 10:05", context_ok=False),
        ],
        now,
        max_age_minutes=10,
    )

    assert [row["symbol"] for row in rows] == ["600001.SH", "600002.SH"]


def test_eligible_alerts_keep_latest_direction_per_stock() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = _eligible_alerts(
        [
            alert("600001.SH", "breakout", "2026-07-20 10:00"),
            alert("600001.SH", "breakdown", "2026-07-20 10:05"),
        ],
        now,
        max_age_minutes=10,
    )

    assert len(rows) == 1
    assert rows[0]["direction"] == "breakdown"


def test_auto_alert_execution_is_deduplicated_and_sells_existing_position() -> None:
    session = make_session()
    buy = alert("600001.SH", "breakout", "2026-07-20 10:05")

    first = execute_auto_alerts(session, [buy], order_amount=100_000)
    duplicate = execute_auto_alerts(session, [buy], order_amount=100_000)

    assert first[0]["status"] == "filled"
    assert duplicate == []
    assert session.query(OrderRecord).count() == 1
    assert session.query(FillRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 10_000
    assert session.query(OrderRecord).one().source == "paper_auto_5m"

    sell = alert("600001.SH", "breakdown", "2026-07-20 10:10")
    sold = execute_auto_alerts(session, [sell], order_amount=100_000)

    assert sold[0]["status"] == "filled"
    assert sold[0]["quantity"] == 10_000
    assert session.query(OrderRecord).count() == 2
    assert session.query(PositionRecord).one().quantity == 0
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_auto_trade_executed").count() == 2
    session.close()


def test_auto_alert_skips_buy_when_position_exists() -> None:
    session = make_session()
    session.add(PositionRecord(symbol="600001.SH", quantity=100, available_quantity=100, avg_cost=Decimal("9")))
    session.commit()

    events = execute_auto_alerts(
        session,
        [alert("600001.SH", "breakout", "2026-07-20 10:05")],
        order_amount=100_000,
    )

    assert events[0]["status"] == "skipped"
    assert events[0]["message"] == "already_holding"
    assert session.query(OrderRecord).count() == 0
    assert session.query(AuditLogRecord).one().action == "paper_auto_signal_skipped"
    session.close()


def test_auto_alert_limits_active_positions_per_board() -> None:
    session = make_session()
    first_three = [
        alert(f"60000{index}.SH", "breakout", "2026-07-20 10:05", board="BOARD-A")
        for index in range(1, 4)
    ]
    first_events = execute_auto_alerts(session, first_three, order_amount=100_000, max_positions_per_board=3)
    fourth = execute_auto_alerts(
        session,
        [alert("600004.SH", "breakout", "2026-07-20 10:10", board="BOARD-A")],
        order_amount=100_000,
        max_positions_per_board=3,
    )

    assert all(row["status"] == "filled" for row in first_events)
    assert fourth[0]["status"] == "skipped"
    assert fourth[0]["message"] == "max_board_positions_reached"
    assert session.query(PositionRecord).filter(PositionRecord.quantity > 0).count() == 3
    session.close()


def test_auto_alert_limits_total_active_positions() -> None:
    session = make_session()
    session.add(PositionRecord(symbol="600001.SH", quantity=100, available_quantity=100, avg_cost=Decimal("10")))
    session.commit()

    events = execute_auto_alerts(
        session,
        [alert("600002.SH", "breakout", "2026-07-20 10:05", board="BOARD-B")],
        order_amount=100_000,
        max_positions=1,
    )

    assert events[0]["status"] == "skipped"
    assert events[0]["message"] == "max_positions_reached"
    session.close()


def test_mobile_success_payload_does_not_expose_provider_response() -> None:
    payload = _bot_result_payload(
        BotSendResult(
            configured=True,
            ok=True,
            provider="serverchan",
            status="200",
            message='{"readkey":"secret-message-key"}',
        )
    )

    assert payload["message"] == "sent"
