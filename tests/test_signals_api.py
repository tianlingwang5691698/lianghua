from fastapi.testclient import TestClient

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
