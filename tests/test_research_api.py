from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models import Base
from apps.api.app.main import app


def test_research_score_endpoint_is_research_only() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get(
        "/research/score?symbol=300750.SZ&period=day&strategy=main_wave_trend&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "300750.SZ"
    assert payload["research_only"] is True
    assert payload["research_enabled"] is True
    assert payload["research_fetch_enabled"] is True
    assert payload["rating"] in {"强关注", "观察", "中性", "回避"}
    assert set(payload["components"]) == {"tech", "sector", "news", "notice", "value", "risk"}
    assert payload["data_status"]["news"] == "local_research_cache"
    assert len(payload["research_events"]) > 0

    app.dependency_overrides.clear()
    session.close()


def test_research_events_endpoint_returns_local_cache_rows() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get("/research/events?symbol=300750.SZ")

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "300750.SZ"
    assert payload["news_count"] >= 1
    assert payload["notice_count"] >= 1
    assert payload["events"][0]["symbol"] == "300750.SZ"

    app.dependency_overrides.clear()
    session.close()


def test_research_event_score_trace_endpoint_is_research_only() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get("/research/event-score-trace?symbol=300750.SZ")

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "300750.SZ"
    assert payload["research_only"] is True
    assert payload["model"] == "deterministic_sentiment_impact_v1"
    assert payload["news"]["count"] >= 1
    assert "final_score_delta" in payload["news"]["event_deltas"][0]

    app.dependency_overrides.clear()
    session.close()


def test_main_wave_research_scan_is_research_only() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get(
        "/research/main-wave/scan?period=day&limit=20000&min_closed_trades=1&max_symbols=5"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"] == "main_wave_trend"
    assert payload["research_only"] is True
    assert payload["scanned"] <= 5
    assert isinstance(payload["candidates"], list)
    if payload["candidates"]:
        row = payload["candidates"][0]
        assert "research_score" in row
        assert "rating" in row
        assert "components" in row
        assert "sort_reason" in row

    app.dependency_overrides.clear()
    session.close()


def test_short_swing_research_scan_is_research_only() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).get("/research/short-swing/scan?limit=20000&max_symbols=5")

    assert response.status_code == 200
    payload = response.json()
    assert payload["strategy"] == "short_swing_1_2d"
    assert payload["research_only"] is True
    assert payload["period"] == "day"
    assert payload["scanned"] <= 5
    assert isinstance(payload["candidates"], list)
    if payload["candidates"]:
        row = payload["candidates"][0]
        assert "quality_score" in row
        assert "research_score" in row
        assert "rating" in row
        assert "signal_time" in row

    app.dependency_overrides.clear()
    session.close()


def test_research_status_defaults_enabled() -> None:
    response = TestClient(app).get("/research/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["enabled"] is True
    assert payload["fetch_enabled"] is True
    assert payload["read_model"] == "sqlite_cache_first"
    assert {row["id"] for row in payload["providers"]} >= {"cninfo", "sse", "szse", "eastmoney"}


def test_research_refresh_reads_cache_without_blocking_on_external_fetch(monkeypatch) -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr("packages.research.fetcher.fetch_cninfo_announcements", lambda *_args, **_kwargs: [])
    monkeypatch.setattr("packages.research.fetcher.fetch_eastmoney_news", lambda *_args, **_kwargs: [])

    response = TestClient(app).post("/research/refresh?symbol=300750.SZ")

    assert response.status_code == 200
    payload = response.json()
    assert payload["enabled"] is True
    assert payload["fetch_enabled"] is True
    assert payload["external_fetch_attempted"] is True
    assert payload["status"] == "cache_ready"
    assert {row["provider"] for row in payload["providers"]} == {"cninfo", "eastmoney"}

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
