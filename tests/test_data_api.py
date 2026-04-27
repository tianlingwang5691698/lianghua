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
