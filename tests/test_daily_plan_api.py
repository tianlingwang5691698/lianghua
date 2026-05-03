from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models import AuditLogRecord, Base, DailyPlanItemRecord
from apps.api.app.main import app


def test_daily_plan_item_can_be_confirmed_and_listed() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    response = client.post("/daily-plan/items", json={
        "plan_date": "2026-05-03",
        "symbol": "300750.SZ",
        "name": "宁德时代",
        "action": "主升浪观察",
        "strategy": "main_wave_trend",
        "reason": "强关注 80.0",
        "status": "confirmed",
    })

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "confirmed"
    assert payload["symbol"] == "300750.SZ"
    assert session.query(DailyPlanItemRecord).count() == 1
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "daily_plan_confirmed").count() == 1

    listed = client.get("/daily-plan/items?plan_date=2026-05-03").json()
    assert len(listed) == 1
    assert listed[0]["action"] == "主升浪观察"
    assert listed[0]["execution_status"] == "unreviewed"
    assert listed[0]["outcome_status"] == "unreviewed"

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_item_can_record_execution_and_outcome() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    response = client.post("/daily-plan/items", json={
        "plan_date": "2026-05-03",
        "symbol": "300750.SZ",
        "name": "宁德时代",
        "action": "主升浪观察",
        "strategy": "main_wave_trend",
        "status": "confirmed",
        "execution_status": "executed",
        "outcome_status": "hit",
        "outcome_return": 0.032,
        "outcome_note": "next day breakout",
    })

    assert response.status_code == 200
    payload = response.json()
    assert payload["execution_status"] == "executed"
    assert payload["outcome_status"] == "hit"
    assert payload["outcome_return"] == 0.032
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "daily_plan_hit").count() == 1

    summary = client.get("/daily-plan/summary?plan_date=2026-05-03").json()
    assert summary["total"] == 1
    assert summary["executed"] == 1
    assert summary["hit"] == 1
    assert summary["hit_rate"] == 1

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_item_rejects_invalid_status() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).post("/daily-plan/items", json={
        "symbol": "300750.SZ",
        "action": "短线观察",
        "strategy": "short_swing_1_2d",
        "status": "done",
    })

    assert response.status_code == 400

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_item_rejects_invalid_outcome_status() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).post("/daily-plan/items", json={
        "symbol": "300750.SZ",
        "action": "短线观察",
        "strategy": "short_swing_1_2d",
        "outcome_status": "great",
    })

    assert response.status_code == 400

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
