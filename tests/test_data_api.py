from fastapi.testclient import TestClient

from apps.api.app.main import app


def test_data_status_endpoint() -> None:
    response = TestClient(app).get("/data/status")

    assert response.status_code == 200
    assert response.json()["provider"] == "csv"
    assert response.json()["live"] is False
    assert response.json()["akshare_enabled"] is False
    assert "akshare_installed" in response.json()
    assert response.json()["tushare_enabled"] is False
    assert response.json()["tushare_token_set"] is False


def test_data_bars_endpoint_reads_csv() -> None:
    response = TestClient(app).get("/data/bars?symbol=000001.SZ&limit=2")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert rows[0]["symbol"] == "000001.SZ"
    assert rows[0]["trade_date"] == "2026-01-04"
    assert rows[1]["close"] == 13.0
