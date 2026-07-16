import json

from fastapi.testclient import TestClient

from app.api import sector_tracker
from app.main import app
from packages.sector_tracker.scanner import moving_average, scan_sector


def _bars(closes: list[float]) -> list[dict[str, object]]:
    return [
        {
            "symbol": "BKTEST",
            "trade_date": f"2026-07-17 10:{index:02d}:00",
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 1000,
        }
        for index, close in enumerate(closes)
    ]


def test_moving_average_uses_configured_window() -> None:
    assert moving_average([1, 2, 3, 4], 3) == [None, None, 2.0, 3.0]


def test_scan_sector_detects_latest_dual_ma_breakout() -> None:
    closes = [10.0] * 100 + [11.0]

    result = scan_sector(_bars(closes), short_ma=77, long_ma=99)

    assert result["ready"] is True
    assert result["signal_now"] is True
    assert result["status"] == "breakout"
    assert result["last_breakout_at"] == "2026-07-17 10:100:00"


def test_scan_sector_reports_missing_history() -> None:
    result = scan_sector(_bars([10.0] * 80), short_ma=77, long_ma=99)

    assert result == {
        "status": "missing",
        "ready": False,
        "bars": 80,
        "required_bars": 100,
        "signal_now": False,
        "last_breakout_at": None,
    }


def test_sector_tracker_refresh_requires_explicit_network_permission() -> None:
    response = TestClient(app).post("/sector-tracker/refresh", json={"allow_network": False})

    assert response.status_code == 400
    assert response.json()["detail"] == "network refresh requires allow_network=true"


def test_sector_tracker_scan_reads_cached_catalog(monkeypatch, tmp_path) -> None:
    market_root = tmp_path / "market"
    cache_root = tmp_path / "sector_tracker"
    cache_root.mkdir()
    (cache_root / "catalog.json").write_text(
        json.dumps({"sectors": [{"code": "BKTEST", "name": "测试板块", "kind": "industry", "change_pct": 1.2}]}),
        encoding="utf-8",
    )
    (cache_root / "BKTEST_5m.json").write_text(json.dumps(_bars([10.0] * 100 + [11.0])), encoding="utf-8")
    monkeypatch.setattr(sector_tracker.settings, "market_data_cache_path", str(market_root))

    response = TestClient(app).get("/sector-tracker/scan?short_ma=77&long_ma=99")

    assert response.status_code == 200
    assert response.json()["signals"] == 1
    assert response.json()["rows"][0]["status"] == "breakout"
