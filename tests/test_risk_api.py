from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models import AuditLogRecord, Base
from app.services.risk_state import set_manual_stop
from apps.api.app.main import app


def test_risk_status_endpoint() -> None:
    set_manual_stop(False)
    response = TestClient(app).get("/risk/status")

    assert response.status_code == 200
    assert "manual_stop" in response.json()


def test_manual_stop_endpoint_records_audit_event() -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = Session(engine)

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).post("/risk/manual-stop", json={"enabled": True, "actor": "tester"})

    assert response.status_code == 200
    assert response.json() == {"enabled": True}
    assert session.query(AuditLogRecord).one().action == "manual_stop_enabled"

    set_manual_stop(False)
    app.dependency_overrides.clear()
    session.close()
