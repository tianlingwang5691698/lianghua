from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models import Base, OrderRecord
from apps.api.app.main import app


def test_standard_signals_endpoint_outputs_buy_and_hold_signal() -> None:
    response = TestClient(app).get("/signals/standard?symbol=000001.SZ&strategy=buy_and_hold&limit=5")

    assert response.status_code == 200
    rows = response.json()
    assert rows == [
        {
            "symbol": "000001.SZ",
            "time": "2026-01-01",
            "side": "buy",
            "price": 10.0,
            "quantity": 100,
            "reason": "buy and hold entry",
            "strategy": "buy_and_hold",
        }
    ]


def test_standard_signals_endpoint_returns_empty_for_unsupported_strategy() -> None:
    response = TestClient(app).get("/signals/standard?symbol=000001.SZ&strategy=unknown")

    assert response.status_code == 200
    assert response.json() == []


def test_standard_signals_endpoint_supports_ma_reversion_w_macd_strategy() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&strategy=ma_reversion_w_macd&limit=160"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_standard_signals_endpoint_supports_main_wave_trend_strategy() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&strategy=main_wave_trend&limit=20000"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)
    buy = next((row for row in response.json() if row["side"] == "buy"), None)
    if buy is not None:
        assert "quality_score" in buy
        assert buy["quality_label"] in {"主升买", "观察买"}


def test_standard_signals_endpoint_supports_main_wave_trend_v3_strategy() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&strategy=main_wave_trend_v3&limit=20000"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_standard_signals_endpoint_supports_short_swing_strategy() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=day&strategy=short_swing_1_2d&limit=20000"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_standard_signals_endpoint_supports_short_quick_strategy() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=30m&strategy=short_quick_v1&limit=20000"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_short_quick_strategy_is_intraday_only() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=day&strategy=short_quick_v1&limit=20000"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_short_swing_strategy_is_daily_only() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=30m&strategy=short_swing_1_2d&limit=5000"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_standard_signals_endpoint_suppresses_unsupported_signal_periods() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=week&strategy=main_wave_trend&limit=20000"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_standard_signals_endpoint_accepts_main_wave_params() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&strategy=main_wave_trend&limit=20000"
        "&breakout_lookback=10&volume_multiplier=2.0&exit_mode=ma13_macd&stop_loss_pct=0.05"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_standard_signals_endpoint_accepts_full_history_limit() -> None:
    response = TestClient(app).get(
        "/signals/standard?symbol=000001.SZ&period=day&strategy=ma_reversion_w_macd&limit=20000"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_signal_performance_endpoint_returns_metrics() -> None:
    response = TestClient(app).get(
        "/signals/performance?symbol=000001.SZ&period=day&strategy=ma_reversion_w_macd&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "000001.SZ"
    assert payload["period"] == "day"
    assert "closed_trades" in payload
    assert "win_rate" in payload
    assert isinstance(payload["trades"], list)


def test_signal_compare_endpoint_returns_strategy_rows() -> None:
    response = TestClient(app).get(
        "/signals/compare?symbol=000001.SZ&period=day&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "000001.SZ"
    assert [row["strategy"] for row in payload["strategies"]] == [
        "main_wave_trend_v2",
        "main_wave_trend_v3",
        "short_swing_1_2d",
    ]
    assert payload["best"] is None or "average_return" in payload["best"]


def test_signal_compare_endpoint_uses_intraday_strategy_split() -> None:
    response = TestClient(app).get(
        "/signals/compare?symbol=000001.SZ&period=30m&limit=20000&refresh=true"
    )

    assert response.status_code == 200
    payload = response.json()
    assert [row["strategy"] for row in payload["strategies"]] == [
        "short_quick_v1",
        "main_wave_trend_v3",
        "ma_reversion_w_macd",
    ]


def test_signal_compare_endpoint_uses_ttl_cache() -> None:
    client = TestClient(app)
    first = client.get("/signals/compare?symbol=000001.SZ&period=day&limit=20000&refresh=true")
    second = client.get("/signals/compare?symbol=000001.SZ&period=day&limit=20000")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["cached"] is False
    assert second.json()["cached"] is True


def test_main_wave_optimize_endpoint_returns_ranked_rows() -> None:
    response = TestClient(app).get(
        "/signals/main-wave/optimize?symbol=000001.SZ&period=day&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"] == "main_wave_trend"
    assert payload["min_closed_trades"] == 10
    assert isinstance(payload["rows"], list)
    if payload["rows"]:
        assert "breakout_lookback" in payload["rows"][0]
        assert "volume_multiplier" in payload["rows"][0]
        assert "eligible" in payload["rows"][0]
        assert "candidate" in payload["rows"][0]
        assert "score" in payload["rows"][0]


def test_main_wave_scan_endpoint_returns_candidates() -> None:
    response = TestClient(app).get(
        "/signals/main-wave/scan?period=day&limit=20000&min_closed_trades=10&max_symbols=5"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"] == "main_wave_trend"
    assert payload["scanned"] <= 5
    assert isinstance(payload["candidates"], list)
    if payload["candidates"]:
        assert "sector_code" in payload["candidates"][0]
        assert "sort_reason" in payload["candidates"][0]


def test_main_wave_optimize_endpoint_suppresses_unsupported_signal_periods() -> None:
    response = TestClient(app).get(
        "/signals/main-wave/optimize?symbol=000001.SZ&period=week&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["period"] == "week"
    assert payload["rows"] == []
    assert payload["recommended"] is None


def test_signal_status_endpoint_marks_executed_signal() -> None:
    session = make_session()
    session.add(OrderRecord(symbol="000001.SZ", side="buy", quantity=100, price=10, status="filled"))
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db

    response = TestClient(app).get("/signals/status?symbol=000001.SZ&strategy=buy_and_hold&limit=5")

    assert response.status_code == 200
    assert response.json()[0]["execution_status"] == "executed"
    assert response.json()[0]["order_id"] == 1

    app.dependency_overrides.clear()
    session.close()


def test_signal_status_endpoint_marks_risk_rejected_signal() -> None:
    session = make_session()
    session.add(
        OrderRecord(
            symbol="000001.SZ",
            side="buy",
            quantity=100,
            price=10,
            status="rejected",
            reason="risk rejected signal order",
        )
    )
    session.commit()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db

    response = TestClient(app).get("/signals/status?symbol=000001.SZ&strategy=buy_and_hold&limit=5")

    assert response.status_code == 200
    assert response.json()[0]["execution_status"] == "risk_rejected"

    app.dependency_overrides.clear()
    session.close()


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return Session(engine)
