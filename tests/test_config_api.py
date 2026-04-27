from fastapi.testclient import TestClient

from apps.api.app.main import app


def test_config_status_endpoint_is_safe_by_default() -> None:
    response = TestClient(app).get("/config/status")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["trading_mode"] == "paper"
    assert data["database_url_set"] is True
    assert data["live_trading_enabled"] is False
    assert data["qmt_enabled"] is False
    assert data["paper_min_return_rate"] == 0.0
    assert data["paper_max_rejected_orders"] == 0
    assert data["errors"] == []
