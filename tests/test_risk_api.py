from fastapi.testclient import TestClient

from apps.api.app.main import app


def test_risk_status_endpoint() -> None:
    response = TestClient(app).get("/risk/status")

    assert response.status_code == 200
    assert "manual_stop" in response.json()
