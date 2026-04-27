from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models import AuditLogRecord, Base
from apps.api.app.main import app


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = Session(engine)
    session.add(AuditLogRecord(actor="system", action="config_check", target_type="startup", detail="ok"))
    session.commit()
    return session


def test_audit_logs_endpoint_is_read_only() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get("/audit/logs")

    assert response.status_code == 200
    assert response.json()[0]["action"] == "config_check"
    assert response.json()[0]["target_type"] == "startup"

    app.dependency_overrides.clear()
    session.close()
