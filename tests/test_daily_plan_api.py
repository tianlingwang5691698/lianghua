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


def test_daily_plan_auto_review_calculates_next_day_hit(monkeypatch) -> None:
    session = make_session()

    def override_db():
        yield session

    monkeypatch.setattr("app.api.daily_plan.market_bars", lambda **_kwargs: [
        {"symbol": "300750.SZ", "trade_date": "2026-05-03", "close": 100},
        {"symbol": "300750.SZ", "trade_date": "2026-05-04", "close": 105},
    ])
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    client.post("/daily-plan/items", json={
        "plan_date": "2026-05-03",
        "symbol": "300750.SZ",
        "name": "宁德时代",
        "action": "主升浪观察",
        "strategy": "main_wave_trend",
        "status": "confirmed",
    })

    response = client.post("/daily-plan/auto-review", json={"plan_date": "2026-05-03"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["reviewed"] == 1
    assert payload["hit"] == 1
    row = client.get("/daily-plan/items?plan_date=2026-05-03").json()[0]
    assert row["outcome_status"] == "hit"
    assert abs(row["outcome_return"] - 0.05) < 1e-9
    assert "auto next-day close" in row["outcome_note"]

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_auto_review_skips_rejected_items(monkeypatch) -> None:
    session = make_session()

    def override_db():
        yield session

    monkeypatch.setattr("app.api.daily_plan.market_bars", lambda **_kwargs: [
        {"symbol": "300750.SZ", "trade_date": "2026-05-03", "close": 100},
        {"symbol": "300750.SZ", "trade_date": "2026-05-04", "close": 105},
    ])
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    client.post("/daily-plan/items", json={
        "plan_date": "2026-05-03",
        "symbol": "300750.SZ",
        "action": "短线观察",
        "strategy": "short_swing_1_2d",
        "status": "rejected",
    })

    response = client.post("/daily-plan/auto-review", json={"plan_date": "2026-05-03"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["reviewed"] == 0
    assert payload["skipped"] == 1
    assert payload["hit_rate"] == 0

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_history_groups_by_date() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    client.post("/daily-plan/items", json={
        "plan_date": "2026-05-02",
        "symbol": "300750.SZ",
        "action": "短线观察",
        "strategy": "short_swing_1_2d",
        "status": "confirmed",
        "outcome_status": "hit",
        "outcome_return": 0.03,
    })
    client.post("/daily-plan/items", json={
        "plan_date": "2026-05-03",
        "symbol": "600519.SH",
        "action": "主升浪观察",
        "strategy": "main_wave_trend",
        "status": "confirmed",
        "outcome_status": "miss",
        "outcome_return": -0.01,
    })

    response = client.get("/daily-plan/history?limit=10")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_days"] == 2
    assert payload["reviewed_days"] == 2
    assert payload["days"][0]["plan_date"] == "2026-05-03"
    assert payload["days"][0]["items"][0]["symbol"] == "600519.SH"
    assert payload["days"][1]["hit"] == 1
    assert payload["strategies"][0]["strategy"] == "main_wave_trend"
    assert payload["strategies"][1]["strategy"] == "short_swing_1_2d"
    assert payload["strategies"][1]["hit_rate"] == 1

    app.dependency_overrides.clear()
    session.close()


def test_daily_plan_elite_pool_returns_research_rows(monkeypatch) -> None:
    calls = []

    def fake_rank_elite_pool(**kwargs):
        calls.append(kwargs)
        return [
            {
                "rank": 1,
                "symbol": "688256.SH",
                "name": "寒武纪",
                "sector": "AI 算力/应用",
                "sector_code": "AI",
                "is_leader": True,
                "score": 110.45,
                "reasons": ["20日动量强"],
            }
        ]

    monkeypatch.setattr("app.api.daily_plan.rank_elite_pool", fake_rank_elite_pool)

    response = TestClient(app).get("/daily-plan/elite-pool?period=30m")

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "research_only_elite_strength_pool"
    assert payload["top"] == 8
    assert payload["applicable_pool_top"] == 8
    assert payload["candidate_id"] == "optimized_30m_elite_5pct_return"
    assert payload["metrics"]["average_return"] == 0.0531
    assert payload["rows"][0]["symbol"] == "688256.SH"
    assert payload["rows"][0]["reasons"] == ["20日动量强"]
    assert calls[0]["top"] == 8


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
