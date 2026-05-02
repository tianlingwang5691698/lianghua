from fastapi.testclient import TestClient

from apps.api.app.main import app


def test_research_score_endpoint_is_research_only() -> None:
    response = TestClient(app).get(
        "/research/score?symbol=300750.SZ&period=day&strategy=main_wave_trend&limit=20000"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "300750.SZ"
    assert payload["research_only"] is True
    assert payload["rating"] in {"强关注", "观察", "中性", "回避"}
    assert set(payload["components"]) == {"tech", "sector", "news", "notice", "value", "risk"}
    assert payload["data_status"]["news"] == "local_research_cache"
    assert len(payload["research_events"]) > 0


def test_research_events_endpoint_returns_local_cache_rows() -> None:
    response = TestClient(app).get("/research/events?symbol=300750.SZ")

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "300750.SZ"
    assert payload["news_count"] >= 1
    assert payload["notice_count"] >= 1
    assert payload["events"][0]["symbol"] == "300750.SZ"
