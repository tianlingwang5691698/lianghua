from fastapi.testclient import TestClient

from apps.api.app.main import app


def test_qmt_status_endpoint_is_disabled_by_default() -> None:
    response = TestClient(app).get("/qmt/status")

    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["live_trading_enabled"] is False
    assert response.json()["market_data"]["enabled"] is False
    assert response.json()["market_data"]["connected"] is False
    assert response.json()["market_data"]["status"] == "disabled"
    assert "OS_NOTE" in response.json()["environment"]
    assert response.json()["environment"]["LIVE_ORDER_EXECUTION"] == "disabled_by_project_rule"


def test_qmt_checklist_endpoint_marks_required_items() -> None:
    response = TestClient(app).get("/qmt/checklist")

    assert response.status_code == 200
    rows = response.json()
    assert {row["key"] for row in rows} == {"windows", "client_path", "account", "xtquant", "simulation_guard"}
    simulation_guard = next(row for row in rows if row["key"] == "simulation_guard")
    assert simulation_guard["ready"] is True


def test_qmt_account_endpoint_is_read_only_disabled_contract() -> None:
    response = TestClient(app).get("/qmt/account")

    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is False
    assert data["status"] == "disabled"
    assert data["cash"] == 0.0
    assert data["market_value"] == 0.0
    assert data["total_assets"] == 0.0
    assert data["message"] == "qmt adapter disabled"


def test_qmt_positions_endpoint_is_read_only_disabled_contract() -> None:
    response = TestClient(app).get("/qmt/positions")

    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is False
    assert data["status"] == "disabled"
    assert data["positions"] == []
    assert data["message"] == "qmt adapter disabled"


def test_qmt_orders_endpoint_is_read_only_disabled_contract() -> None:
    response = TestClient(app).get("/qmt/orders")

    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is False
    assert data["status"] == "disabled"
    assert data["orders"] == []
    assert data["message"] == "qmt adapter disabled"
