from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AuditLogRecord, Base, FillRecord, OrderRecord, PaperRunResultRecord, PositionRecord
from app.services.risk_state import set_manual_stop
from app.services.paper_auto_trader import paper_auto_trader
from apps.api.app.main import app


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = Session(engine)
    session.add(PositionRecord(symbol="000001.SZ", quantity=100, available_quantity=100, avg_cost=Decimal("10")))
    session.add(OrderRecord(symbol="000001.SZ", side="buy", quantity=100, price=Decimal("10"), status="filled"))
    session.flush()
    session.add(FillRecord(order_id=1, symbol="000001.SZ", side="buy", quantity=100, price=Decimal("10")))
    session.add(AuditLogRecord(actor="system", action="sample_paper_run_completed", target_type="paper_run"))
    session.add(AuditLogRecord(actor="system", action="market_cache_warm_completed", target_type="market_data", target_id="000001.SZ"))
    session.add(
        PaperRunResultRecord(
            strategy="moving_average_cross",
            symbol="000001",
            initial_cash=Decimal("10000"),
            final_cash=Decimal("9000"),
            return_rate=Decimal("-0.1"),
            order_count=1,
            filled_order_count=1,
            rejected_order_count=0,
            position_count=1,
            evaluation_status="fail",
            evaluation_reason="negative_return",
            status="completed",
        )
    )
    session.commit()
    return session


def test_paper_query_endpoints() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    position = client.get("/paper/positions").json()[0]
    assert position["symbol"] == "000001.SZ"
    assert position["name"] == "平安银行"
    assert position["available_quantity"] == 0
    latest_price = float(position["latest_price"])
    assert latest_price > 0
    assert position["market_value"] == latest_price * 100
    assert position["cost_value"] == 1000.0
    assert position["unrealized_pnl"] == pytest.approx((latest_price - 10) * 100)
    assert position["pnl_rate"] == pytest.approx(latest_price / 10 - 1)
    assert position["buy_time"] is not None
    assert position["sell_time"] is None
    assert position["buy_reason"] == "策略站上"
    session.add(PositionRecord(symbol="600519.SH", quantity=0, available_quantity=0, avg_cost=Decimal("1400")))
    session.commit()
    assert all(row["quantity"] != 0 for row in client.get("/paper/positions").json())
    closed = client.get("/paper/closed-positions").json()
    assert closed[0]["symbol"] == "600519.SH"
    assert closed[0]["quantity"] == 0
    order = client.get("/paper/orders").json()[0]
    assert order["status"] == "filled"
    assert order["price"] == 10.0
    assert order["source"] == "paper"
    assert "reason" in order
    fill = client.get("/paper/fills").json()[0]
    assert fill["quantity"] == 100
    assert fill["order_id"] == 1
    assert fill["amount"] == 1000.0
    assert fill["name"] == "平安银行"
    assert "created_at" in fill
    assert fill["buy_time"] is not None
    assert fill["sell_time"] is None
    assert fill["reason"] == "策略站上"
    account = client.get("/paper/account").json()
    assert account["cash"] == 9999000.0
    assert account["market_value"] == latest_price * 100
    assert account["total_assets"] == 9999000.0 + latest_price * 100
    assert account["unrealized_pnl"] == pytest.approx((latest_price - 10) * 100)
    timeline = client.get("/paper/timeline").json()
    assert {event["type"] for event in timeline} >= {"audit", "market", "order", "fill"}
    market_event = next(event for event in timeline if event["type"] == "market")
    assert market_event["title"] == "行情缓存刷新完成"
    run = client.get("/paper/runs").json()[0]
    assert run["strategy"] == "moving_average_cross"
    assert run["filled_order_count"] == 1
    assert run["rejected_order_count"] == 0
    assert run["evaluation_status"] == "fail"
    report = client.get("/paper/report").json()
    assert report["summary"]["run_count"] == 1
    assert report["summary"]["failed"] == 1
    assert any(row["action"] == "sample_paper_run_completed" for row in report["audit_logs"])
    performance = client.get("/paper/auto/performance").json()
    assert performance["closed_trades"] == 0
    assert performance["win_rate"] == 0.0

    app.dependency_overrides.clear()
    session.close()


def test_paper_trade_payload_exposes_ma_reason_and_chart_context() -> None:
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.flush()
    order = OrderRecord(
        symbol="000001.SZ",
        side="buy",
        quantity=100,
        price=Decimal("10"),
        status="filled",
        source="paper_auto_5m",
        reason="sector_ma77_99;board=银行;board_code=GLBANK;name=平安银行;period=5m;ma_window=77;signal_time=2026-07-20 10:05",
    )
    session.add(order)
    session.flush()
    session.add(FillRecord(order_id=order.id, symbol="000001.SZ", side="buy", quantity=100, price=Decimal("10")))
    session.add(PositionRecord(symbol="000001.SZ", quantity=100, available_quantity=100, avg_cost=Decimal("10")))
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    position = client.get("/paper/positions").json()[0]
    fill = client.get("/paper/fills").json()[0]

    assert position["board_code"] == "GLBANK"
    assert position["buy_reason"] == "5分钟站上MA77 · 银行"
    assert fill["source"] == "paper_auto_5m"
    assert fill["board_code"] == "GLBANK"
    assert fill["buy_time"] is not None
    assert fill["sell_time"] is None
    assert fill["reason"] == "5分钟站上MA77 · 银行"

    app.dependency_overrides.clear()
    session.close()


def test_paper_auto_performance_reports_closed_trade_win_rate() -> None:
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.flush()
    buy = OrderRecord(symbol="600001.SH", side="buy", quantity=1000, price=Decimal("10"), status="filled", source="paper_auto_5m")
    session.add(buy)
    session.flush()
    session.add(FillRecord(order_id=buy.id, symbol="600001.SH", side="buy", quantity=1000, price=Decimal("10")))
    sell = OrderRecord(symbol="600001.SH", side="sell", quantity=1000, price=Decimal("11"), status="filled", source="paper_auto_5m")
    session.add(sell)
    session.flush()
    session.add(FillRecord(order_id=sell.id, symbol="600001.SH", side="sell", quantity=1000, price=Decimal("11")))
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    payload = TestClient(app).get("/paper/auto/performance").json()

    assert payload["closed_trades"] == 1
    assert payload["wins"] == 1
    assert payload["win_rate"] == 1.0
    assert payload["average_return"] == 0.1
    assert payload["realized_pnl"] == 1000.0

    activity = TestClient(app).get("/paper/auto/transactions").json()
    assert activity["summary"] == payload
    assert [row["side"] for row in activity["rows"]] == ["sell", "buy"]
    assert activity["rows"][0]["realized_pnl"] == 1000.0
    assert activity["rows"][0]["return_rate"] == 0.1
    assert activity["rows"][1]["realized_pnl"] is None

    trades = TestClient(app).get("/paper/auto/trades").json()
    assert len(trades) == 1
    assert trades[0]["status"] == "closed"
    assert trades[0]["quantity"] == 1000
    assert trades[0]["buy_price"] == 10.0
    assert trades[0]["sell_price"] == 11.0
    assert trades[0]["realized_pnl"] == 1000.0
    assert trades[0]["return_rate"] == 0.1
    assert trades[0]["buy_time"] is not None
    assert trades[0]["sell_time"] is not None

    app.dependency_overrides.clear()
    session.close()


def test_paper_auto_trades_keeps_open_and_partial_trade_history() -> None:
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.flush()
    buy = OrderRecord(
        symbol="600001.SH",
        side="buy",
        quantity=1000,
        price=Decimal("10"),
        status="filled",
        source="paper_auto_continuation_5m",
        reason="sector_higher_timeframe_continuation_5m;entry_strategy=higher_timeframe_continuation_5m;entry_variant=leader_retest_5m;leader_score=72.5",
    )
    session.add(buy)
    session.flush()
    session.add(FillRecord(order_id=buy.id, symbol="600001.SH", side="buy", quantity=1000, price=Decimal("10")))
    sell = OrderRecord(
        symbol="600001.SH",
        side="sell",
        quantity=400,
        price=Decimal("9.5"),
        status="filled",
        source="paper_auto_5m",
        reason="sector_ma77_99;exit_strategy=completed_dual_ma_state_5m_15m",
    )
    session.add(sell)
    session.flush()
    session.add(FillRecord(order_id=sell.id, symbol="600001.SH", side="sell", quantity=400, price=Decimal("9.5")))
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    trades = TestClient(app).get("/paper/auto/trades").json()

    assert [row["status"] for row in trades] == ["closed", "open"]
    assert trades[0]["quantity"] == 400
    assert trades[0]["realized_pnl"] == -200.0
    assert trades[0]["return_rate"] == -0.05
    assert trades[0]["entry_variant"] == "leader_retest_5m"
    assert trades[0]["leader_score"] == 72.5
    assert trades[1]["quantity"] == 600
    assert trades[1]["realized_pnl"] is None

    activity = TestClient(app).get("/paper/auto/transactions").json()
    assert [row["side"] for row in activity["rows"]] == ["sell", "buy"]
    assert activity["rows"][0]["quantity"] == 400
    assert activity["rows"][0]["realized_pnl"] == -200.0
    assert activity["rows"][0]["return_rate"] == -0.05

    app.dependency_overrides.clear()
    session.close()


def test_run_sample_paper_trading_endpoint() -> None:
    set_manual_stop(False)
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.query(PaperRunResultRecord).delete()
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    response = client.post("/paper/run-sample")

    assert response.status_code == 200
    assert response.json()["orders"] == 1
    assert session.query(OrderRecord).count() == 1
    assert session.query(FillRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 100
    run = session.query(PaperRunResultRecord).one()
    assert run.strategy == "moving_average_cross"
    assert run.filled_order_count == 1
    assert run.rejected_order_count == 0
    assert run.evaluation_status == "fail"
    assert run.evaluation_reason == "negative_return"
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "sample_paper_run_completed").count() >= 1

    app.dependency_overrides.clear()
    session.close()


def test_run_sample_paper_trading_blocked_by_manual_stop() -> None:
    set_manual_stop(True)
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.query(PaperRunResultRecord).delete()
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    response = client.post("/paper/run-sample")

    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "manual_stop"
    assert session.query(OrderRecord).count() == 0
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "sample_paper_run_blocked").count() == 1

    set_manual_stop(False)
    app.dependency_overrides.clear()
    session.close()


def test_execute_signal_places_paper_order() -> None:
    set_manual_stop(False)
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.query(PaperRunResultRecord).delete()
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    response = client.post("/paper/execute-signal?symbol=000001.SZ&strategy=buy_and_hold")

    assert response.status_code == 200
    assert response.json()["status"] == "filled"
    assert response.json()["symbol"] == "000001.SZ"
    assert session.query(OrderRecord).count() == 1
    assert session.query(FillRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 100
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_signal_executed").count() == 1

    app.dependency_overrides.clear()
    session.close()


def test_execute_signal_blocked_by_manual_stop() -> None:
    set_manual_stop(True)
    session = make_session()
    session.query(FillRecord).delete()
    session.query(OrderRecord).delete()
    session.query(PositionRecord).delete()
    session.query(PaperRunResultRecord).delete()
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    response = client.post("/paper/execute-signal?symbol=000001.SZ&strategy=buy_and_hold")

    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "manual_stop"
    assert session.query(OrderRecord).count() == 0
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_signal_blocked").count() == 1

    set_manual_stop(False)
    app.dependency_overrides.clear()
    session.close()


def test_paper_auto_status_and_control() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    paper_auto_trader.set_enabled(False)
    paper_auto_trader.set_mobile_notifications(False)

    assert client.get("/paper/auto/status").json()["enabled"] is False
    enabled = client.post("/paper/auto/control", json={"enabled": True})
    assert enabled.status_code == 200
    assert enabled.json()["enabled"] is True
    assert enabled.json()["period"] == "5m"
    assert enabled.json()["initial_cash"] == 10000000.0
    assert enabled.json()["order_amount"] == 100000.0
    assert enabled.json()["max_positions"] == 100
    assert enabled.json()["max_positions_per_board"] == 6
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_auto_enabled").count() == 1

    notifications = client.post("/paper/auto/notifications", json={"enabled": True})
    assert notifications.status_code == 200
    assert notifications.json()["mobile_notify_enabled"] is True
    stopped = client.post("/paper/auto/notifications", json={"enabled": False})
    assert stopped.status_code == 200
    assert stopped.json()["mobile_notify_enabled"] is False
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_mobile_notification_enabled").count() == 1
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_mobile_notification_disabled").count() == 1

    paper_auto_trader.set_enabled(False)
    paper_auto_trader.set_mobile_notifications(False)
    app.dependency_overrides.clear()
    session.close()
