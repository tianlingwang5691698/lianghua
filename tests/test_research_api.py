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
    assert payload["data_status"]["news"] == "placeholder"
