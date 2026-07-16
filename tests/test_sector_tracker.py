import json

from fastapi.testclient import TestClient

from app.api import sector_tracker
from app.main import app
from packages.sector_tracker.eastmoney import EastmoneySectorConfig, EastmoneySectorProvider
from packages.sector_tracker.guolian_blocks import GuolianBlockConfig, GuolianBlockProvider
from packages.sector_tracker.scanner import moving_average, scan_leading_members, scan_sector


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


def test_sector_selection_requires_explicit_network_permission() -> None:
    response = TestClient(app).post(
        "/sector-tracker/select",
        json={"allow_network": False, "code": "BKTEST"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "sector selection requires allow_network=true"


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


def test_sector_catalog_reads_all_pages(monkeypatch) -> None:
    provider = EastmoneySectorProvider(EastmoneySectorConfig(enabled=True))

    def page(kind: str, number: int):
        prefix = "I" if kind == "industry" else "C"
        start = (number - 1) * 100
        count = 100 if number < 3 else 5
        return {
            "total": 205,
            "diff": [
                {"f12": f"{prefix}{start + index:03d}", "f14": f"板块{start + index}", "f3": 1.0}
                for index in range(count)
            ],
        }

    monkeypatch.setattr(provider, "_catalog_page", page)

    rows = provider.get_catalog("all")

    assert len(rows) == 410
    assert rows[204]["code"] == "I204"
    assert rows[-1]["code"] == "C204"


def test_guolian_block_provider_matches_sector_name_and_members(tmp_path) -> None:
    path = tmp_path / "block_industry.ini"
    path.write_bytes(
        "[BLOCK_NAME_MAP_TABLE]\nD04E=影视院线Ⅲ\n[BLOCK_STOCK_CONTEXT]\nD04E=33:000802,17:600088,\n".encode("gbk")
    )
    provider = GuolianBlockProvider(GuolianBlockConfig(tmp_path))

    rows = provider.get_constituents("院线", "industry")

    assert [row["symbol"] for row in rows] == ["000802.SZ", "600088.SH"]
    assert rows[0]["block_name"] == "影视院线Ⅲ"


def test_leading_members_trigger_sector_prestart() -> None:
    board_bars = _bars([10.0] * 100 + [9.95])
    member_rows = [
        {"symbol": "000001.SZ", "name": "领先一", "change_pct": 2.0},
        {"symbol": "000002.SZ", "name": "领先二", "change_pct": 1.8},
    ]
    member_bars = {
        "000001.SZ": _bars([10.0] * 100 + [11.0]),
        "000002.SZ": _bars([10.0] * 100 + [10.8]),
    }
    for rows in member_bars.values():
        rows[-1]["volume"] = 3000

    result = scan_leading_members(board_bars, member_rows, member_bars, short_ma=77, long_ma=99)

    assert result["prestart"] is True
    assert result["leading_count"] == 2
    assert all(row["is_leading"] for row in result["leaders"])
