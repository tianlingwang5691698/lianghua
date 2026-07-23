import base64
from datetime import date, datetime
import json
import plistlib

from fastapi.testclient import TestClient

from app.api import sector_tracker
from app.main import app
from packages.sector_tracker.eastmoney import EastmoneySectorConfig, EastmoneySectorProvider
from packages.sector_tracker.emotion_pilot import analyze_emotion_pilot
from packages.sector_tracker.guolian_blocks import GuolianBlockConfig, GuolianBlockProvider
from packages.sector_tracker.scanner import adaptive_board_near_threshold_pct, historical_leader_lookback_bars, moving_average, scan_five_minute_entry_setups, scan_leading_members, scan_sector
from packages.sector_tracker.store import SectorTrackerStore, _completed_bar_count, _period_bucket
import packages.sector_tracker.store as sector_store_module
from packages.data.sina_minute_provider import _parse_payload, _sina_symbol
from packages.core.entities import Bar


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


def _indexed_bars(closes: list[float]) -> list[dict[str, object]]:
    rows = _bars(closes)
    for index, row in enumerate(rows):
        row["trade_date"] = f"{index:03d}"
    return rows


def test_completed_bar_count_excludes_future_interval_without_live_quote() -> None:
    bars = [
        {"trade_date": "2026-07-21 10:00:00"},
        {"trade_date": "2026-07-21 10:15:00"},
    ]

    count = _completed_bar_count(
        bars,
        {},
        "15m",
        now=datetime(2026, 7, 21, 10, 5),
    )

    assert count == 1


def test_afternoon_open_quote_enters_first_five_minute_bucket() -> None:
    assert _period_bucket("2026-07-21 13:00:00", "5m") == "2026-07-21 13:05:00"
    assert _period_bucket("2026-07-21 12:59:59", "5m") is None


def _emotion_bars(count: int = 120) -> list[dict[str, object]]:
    rows = []
    for index in range(count):
        close = 120.0 + index * 0.4 if index <= 80 else 152.0 - (index - 80) * 0.8
        rows.append(
            {
                "symbol": "002409.SZ",
                "trade_date": f"2026-07-{index // 24 + 1:02d} {9 + index % 8:02d}:30",
                "open": close,
                "high": close + 1,
                "low": close - 1,
                "close": close,
                "volume": 1000 + index,
            }
        )
    rows[10].update({"low": 100.0, "close": 101.0})
    rows[80].update({"high": 200.0, "close": 198.0})
    rows[110].update({"low": 117.45, "close": 118.0})
    rows[-1].update({"low": 128.0, "close": 130.0})
    return rows


def test_emotion_pilot_calculates_research_only_fibonacci_state() -> None:
    bars = _emotion_bars()

    result = analyze_emotion_pilot(
        {period: bars for period in ("5m", "15m", "60m", "day", "week")},
        symbol="002409.SZ",
        name="雅克科技",
        latest_price=130.0,
        change_pct=5.0,
        as_of="2026-07-21 10:30:00",
    )

    assert result["available"] is True
    assert result["research_only"] is True
    assert result["symbol"] == "002409.SZ"
    assert len(result["rebound_levels"]) == 4
    assert 0 <= float(result["panic_score"]) <= 100
    assert 0 <= float(result["euphoria_score"]) <= 100


def test_emotion_pilot_returns_nearest_resistance_when_price_is_near_level() -> None:
    bars = _emotion_bars()

    result = analyze_emotion_pilot(
        {period: bars for period in ("5m", "15m", "60m", "day", "week")},
        symbol="002409.SZ",
        name="雅克科技",
        latest_price=147.0,
        change_pct=1.0,
    )

    assert result["sell"]["status"] == "near"
    assert result["sell"]["nearest_resistance"] is not None


def test_emotion_analysis_supports_a_decline_whose_peak_is_first() -> None:
    bars = [
        {
            "symbol": "600000.SH",
            "trade_date": f"2026-{index + 1:03d}",
            "open": 200.0 - index,
            "high": 201.0 - index,
            "low": 199.0 - index,
            "close": 200.0 - index,
            "volume": 1000,
        }
        for index in range(120)
    ]

    result = analyze_emotion_pilot(
        {period: bars for period in ("5m", "15m", "60m", "day", "week")},
        symbol="600000.SH",
        name="浦发银行",
        latest_price=81.0,
    )

    assert result["available"] is True
    assert result["anchors"]["day"]["high_at"] == "2026-001"


def test_emotion_analysis_api_supports_any_valid_stock_symbol(monkeypatch) -> None:
    bars = _emotion_bars()

    class FakeStore:
        @staticmethod
        def read_member_bars(symbol: str, period: str) -> list[dict[str, object]]:
            assert symbol == "600000.SH"
            return bars

    monkeypatch.setattr(sector_tracker, "_store", lambda: FakeStore())
    monkeypatch.setattr(sector_tracker.sector_quote_cache, "focus_symbols", lambda _symbols: None)
    monkeypatch.setattr(
        sector_tracker.sector_quote_cache,
        "quotes",
        lambda: {"600000.SH": {"latest": 130.0, "change_pct": 5.0, "latest_time": "2026-07-21 10:30:00"}},
    )

    response = TestClient(app).get("/sector-tracker/emotion-pilot/600000.SH?name=浦发银行")
    rejected = TestClient(app).get("/sector-tracker/emotion-pilot/not-a-stock")

    assert response.status_code == 200
    assert response.json()["research_only"] is True
    assert response.json()["symbol"] == "600000.SH"
    assert response.json()["name"] == "浦发银行"
    assert rejected.status_code == 400


def test_adaptive_board_near_threshold_uses_atr_and_caps_range() -> None:
    flat = _bars([100.0] * 16)
    volatile = _bars([100.0] * 16)
    for row in volatile:
        row["high"] = 104.0
        row["low"] = 96.0

    assert adaptive_board_near_threshold_pct(flat) == 1.5
    assert adaptive_board_near_threshold_pct(volatile) == 3.5


def test_member_scan_ranks_strongest_stock_first() -> None:
    board = _indexed_bars([10.0] * 8)
    strong = _indexed_bars([9.8, 9.9, 10.0, 10.1, 10.2, 10.3, 10.5, 10.8])
    weak = _indexed_bars([10.2, 10.15, 10.1, 10.05, 10.0, 9.98, 9.96, 9.95])
    members = [
        {"symbol": "STRONG", "name": "强股", "change_pct": 3.0},
        {"symbol": "WEAK", "name": "弱股", "change_pct": -0.1},
    ]

    payload = scan_leading_members(
        board,
        members,
        {"STRONG": strong, "WEAK": weak},
        short_ma=3,
        long_ma=5,
    )

    assert [row["name"] for row in payload["members"]] == ["强股", "弱股"]
    assert [row["ma_rank"] for row in payload["members"]] == [1, 2]
    assert payload["members"][0]["strength_score"] > payload["members"][1]["strength_score"]


def test_sector_scan_ranks_strongest_board_first(tmp_path) -> None:
    class EmptyProvider:
        pass

    class CatalogProvider:
        @staticmethod
        def get_watchlist_blocks() -> list[dict[str, object]]:
            return [
                {"code": "STRONG", "name": "强板块", "kind": "watchlist"},
                {"code": "WEAK", "name": "弱板块", "kind": "watchlist"},
            ]

    store = SectorTrackerStore(tmp_path, EmptyProvider(), CatalogProvider(), EmptyProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "STRONG_15m.json", _indexed_bars([10, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7]))
    store._write_json(tmp_path / "WEAK_15m.json", _indexed_bars([10.7, 10.6, 10.5, 10.4, 10.3, 10.2, 10.1, 10.0]))

    rows = store.scan(short_ma=3, long_ma=5, period="15m")

    assert [row["name"] for row in rows] == ["强板块", "弱板块"]
    assert [row["ma_rank"] for row in rows] == [1, 2]
    assert float(rows[0]["strength_score"]) > float(rows[1]["strength_score"])
    assert float(rows[0]["closest_ma_distance_pct"]) > 0
    assert float(rows[1]["closest_ma_distance_pct"]) < 0


def _write_watchlist_group(root, name: str = "我的板块") -> None:
    public = root / "blockstock_test" / "public"
    public.mkdir(parents=True)
    prefix = "blockstock_test__public__"
    (public / f"{prefix}CAA=.dat").write_bytes(
        plistlib.dumps({"$objects": ["$null", {}, b"", {"NS.data": b"\x0a\x02" + b"23"}]}, fmt=plistlib.FMT_BINARY)
    )
    encoded_name = base64.b64encode(name.encode("gbk")).rstrip(b"=")
    stock_payload = b"000001|600000|,33|17|"
    group_payload = b"\x0a" + bytes([len(encoded_name)]) + encoded_name + b"\x12\x00\x1a" + bytes([len(stock_payload)]) + stock_payload
    group_key = base64.b64encode(bytes([0x08, 0x23])).decode()
    (public / f"{prefix}{group_key}.dat").write_bytes(
        plistlib.dumps({"$objects": ["$null", {}, b"", {"NS.data": group_payload}]}, fmt=plistlib.FMT_BINARY)
    )


def test_moving_average_uses_configured_window() -> None:
    assert moving_average([1, 2, 3, 4], 3) == [None, None, 2.0, 3.0]


def test_five_minute_entry_setup_detects_retest_restart() -> None:
    rows = _indexed_bars([10.0] * 5 + [11.0, 10.6, 11.2])
    rows[-2].update({"trade_date": "2026-07-20 09:45:00", "low": 10.5, "high": 10.8})
    rows[-1].update({"trade_date": "2026-07-20 09:50:00", "high": 11.3})
    rows[-3]["trade_date"] = "2026-07-20 09:40:00"

    setup = scan_five_minute_entry_setups(rows, short_ma=3, long_ma=5)["retest"]

    assert setup is not None
    assert setup["variant"] == "leader_retest_5m"
    assert setup["confirmed_at"] == "2026-07-20 09:50:00"


def test_five_minute_entry_setup_detects_opening_volume_breakout() -> None:
    rows: list[dict[str, object]] = []
    for day in range(1, 11):
        rows.append(
            {
                "symbol": "600001.SH",
                "trade_date": f"2026-07-{day:02d} 09:35:00",
                "open": 10.0,
                "high": 10.1,
                "low": 9.9,
                "close": 10.0,
                "volume": 100,
            }
        )
    rows.extend(
        [
            {
                "symbol": "600001.SH",
                "trade_date": "2026-07-20 09:35:00",
                "open": 10.1,
                "high": 10.5,
                "low": 10.0,
                "close": 10.4,
                "volume": 200,
            },
            {
                "symbol": "600001.SH",
                "trade_date": "2026-07-20 09:40:00",
                "open": 10.4,
                "high": 10.7,
                "low": 10.3,
                "close": 10.6,
                "volume": 180,
            },
        ]
    )

    setup = scan_five_minute_entry_setups(rows, short_ma=3, long_ma=5)["opening_continuation"]

    assert setup is not None
    assert setup["variant"] == "opening_continuation_5m"
    assert setup["opening_volume_ratio"] == 2.0


def test_scan_sector_detects_latest_dual_ma_breakout() -> None:
    closes = [10.0] * 100 + [11.0]

    result = scan_sector(_bars(closes), short_ma=77, long_ma=99)

    assert result["ready"] is True
    assert result["signal_now"] is True
    assert result["breakdown_now"] is False
    assert result["status"] == "breakout"
    assert result["last_breakout_at"] == "2026-07-17 10:100:00"
    assert result["last_breakout_price"] == 11.0
    assert result["last_breakout_confirmed"] is True


def test_scan_sector_calls_downward_cross_a_breakdown() -> None:
    result = scan_sector(_bars([10.0] * 100 + [9.0]), short_ma=77, long_ma=99)

    assert result["signal_now"] is False
    assert result["breakdown_now"] is True
    assert result["status"] == "breakdown"
    assert result["last_breakdown_at"] == "2026-07-17 10:100:00"
    assert result["last_breakdown_price"] == 9.0
    assert result["last_breakdown_confirmed"] is True
    assert result["last_cross_direction"] == "breakdown"


def test_scan_sector_keeps_rebound_cross_but_marks_trend_unconfirmed() -> None:
    closes = [100.0] * 120
    closes[100] = 200.0
    closes.append(150.0)

    result = scan_sector(_bars(closes), short_ma=77, long_ma=99)

    assert result["signal_now"] is True
    assert result["last_breakout_at"] == "2026-07-17 10:120:00"
    assert result["last_breakout_confirmed"] is False


def test_scan_sector_keeps_pullback_cross_but_marks_trend_unconfirmed() -> None:
    closes = [200.0] * 120
    closes[100] = 100.0
    closes.append(150.0)

    result = scan_sector(_bars(closes), short_ma=77, long_ma=99)

    assert result["breakdown_now"] is True
    assert result["last_breakdown_at"] == "2026-07-17 10:120:00"
    assert result["last_breakdown_confirmed"] is False


def test_scan_sector_separates_each_ma_cross_from_dual_state() -> None:
    result = scan_sector(_bars([8.0, 8.0, 8.0, 8.0, 12.0, 10.0, 12.0]), short_ma=3, long_ma=5)

    assert result["signal_now"] is True
    assert result["ma_state"] == "above_both"
    assert result["last_breakout_mas"] == [3]
    assert result["ma_crosses"]["3"]["breakout_now"] is True
    assert result["ma_crosses"]["5"]["breakout_now"] is False


def test_scan_sector_keeps_two_latest_crosses_per_direction_for_each_ma() -> None:
    result = scan_sector(_indexed_bars([10, 10, 10, 10, 10, 8, 12, 8, 12, 8, 12]), short_ma=3, long_ma=5)

    assert [row["at"] for row in result["ma_crosses"]["3"]["recent_breakouts"]] == ["010", "008"]
    assert [row["at"] for row in result["ma_crosses"]["3"]["recent_breakdowns"]] == ["009", "007"]
    assert [row["at"] for row in result["ma_crosses"]["5"]["recent_breakouts"]] == ["010", "008"]
    assert [row["at"] for row in result["ma_crosses"]["5"]["recent_breakdowns"]] == ["009", "007"]


def test_scan_sector_warns_only_when_price_approaches_ma() -> None:
    upward = scan_sector(_bars([10.0] * 99 + [9.8, 9.9]), short_ma=77, long_ma=99)
    downward = scan_sector(_bars([10.0] * 99 + [10.2, 10.1]), short_ma=77, long_ma=99)

    assert upward["ma_crosses"]["77"]["approaching_now"] is True
    assert upward["ma_crosses"]["77"]["approach_direction"] == "breakout"
    assert downward["ma_crosses"]["77"]["approaching_now"] is True
    assert downward["ma_crosses"]["77"]["approach_direction"] == "breakdown"


def test_scan_sector_rejects_rebound_cross_after_prior_downtrend() -> None:
    result = scan_sector(_bars([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0]), short_ma=3, long_ma=5)

    assert result["signal_now"] is True
    assert result["last_breakout_confirmed"] is False
    assert result["ma_crosses"]["3"]["last_breakout_confirmed"] is False
    assert result["ma_crosses"]["5"]["last_breakout_confirmed"] is False


def test_scan_sector_confirms_rebound_when_next_close_holds_above_both_mas() -> None:
    result = scan_sector(_bars([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0, 18.0]), short_ma=3, long_ma=5)

    assert result["last_breakout_at"] == "2026-07-17 10:06:00"
    assert result["last_breakout_confirmed"] is True
    assert result["last_breakout_confirmation"] == "rebound"
    assert result["last_confirmed_breakout_at"] == "2026-07-17 10:06:00"
    assert result["ma_crosses"]["5"]["last_breakout_confirmation"] == "rebound"
    assert result["ma_crosses"]["5"]["breakout_confirmation_now"] is True
    assert result["ma_crosses"]["5"]["last_breakout_confirmation_at"] == "2026-07-17 10:07:00"


def test_scan_sector_does_not_use_unfinished_next_bar_for_rebound_confirmation() -> None:
    closes = [20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0, 18.0]

    result = scan_sector(_bars(closes), short_ma=3, long_ma=5, completed_bars=len(closes) - 1)

    assert result["last_breakout_confirmation"] == "pending"
    assert result["last_breakout_confirmed"] is False
    assert result["ma_crosses"]["5"]["breakout_confirmation_now"] is False


def test_scan_sector_marks_rebound_failed_only_after_price_returns_below_both_in_downtrend() -> None:
    pending = scan_sector(_bars([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0]), short_ma=3, long_ma=5)
    failed = scan_sector(_bars([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0, 14.0, 13.0]), short_ma=3, long_ma=5)

    assert pending["last_breakout_confirmation"] == "pending"
    assert failed["last_breakout_confirmation"] == "failed"
    assert failed["last_breakout_confirmed"] is False
    assert failed["last_breakdown_confirmed"] is True


def test_scan_sector_reports_symmetric_trend_and_ma_distance() -> None:
    upward = scan_sector(_bars([10.0] * 100 + [10.1]), short_ma=77, long_ma=99)
    downward = scan_sector(_bars([10.0] * 100 + [9.9]), short_ma=77, long_ma=99)

    assert upward["trend_direction"] == "up"
    assert upward["up_distance_pct"] > 0
    assert downward["trend_direction"] == "down"
    assert downward["down_distance_pct"] < 0


def test_member_downward_cross_is_labeled_breakdown() -> None:
    result = scan_leading_members(
        _bars([10.0] * 99 + [9.95, 9.94]),
        [{"symbol": "000001.SZ", "name": "测试股"}],
        {"000001.SZ": _bars([10.0] * 100 + [9.0])},
        short_ma=77,
        long_ma=99,
    )

    member = result["members"][0]
    assert member["status"] == "breakdown"
    assert member["signal_now"] is False
    assert member["breakdown_now"] is True
    assert member["last_breakdown_price"] == 9.0
    assert member["closest_ma_distance_pct"] < 0


def test_scan_sector_reports_missing_history() -> None:
    result = scan_sector(_bars([10.0] * 80), short_ma=77, long_ma=99)

    assert result["status"] == "missing"
    assert result["ready"] is False
    assert result["bars"] == 80
    assert result["required_bars"] == 100
    assert result["last_breakout_confirmation"] is None
    assert result["last_breakdown_confirmation"] is None
    assert result["ma_crosses"]["77"]["last_breakout_confirmation"] is None
    assert result["ma_crosses"]["99"]["last_breakdown_confirmation"] is None


def test_sector_tracker_refresh_requires_explicit_network_permission() -> None:
    response = TestClient(app).post("/sector-tracker/refresh", json={"allow_network": False})

    assert response.status_code == 400
    assert response.json()["detail"] == "network refresh requires allow_network=true"


def test_sector_scan_reuses_memory_result(monkeypatch) -> None:
    class Store:
        calls = 0

        @classmethod
        def scan(cls, **_kwargs):
            cls.calls += 1
            return [{"code": "BKTEST", "ready": True, "signal_now": False, "breakdown_now": False}]

    monkeypatch.setattr(sector_tracker, "_store", lambda network_enabled=False: Store())
    sector_tracker._clear_scan_cache()

    first = sector_tracker.scan(period="15m")
    second = sector_tracker.scan(period="15m")

    assert first == second
    assert Store.calls == 1
    sector_tracker._clear_scan_cache()


def test_sector_scan_reuses_persisted_result_after_memory_reset(monkeypatch, tmp_path) -> None:
    class Store:
        calls = 0

        @classmethod
        def scan(cls, **_kwargs):
            cls.calls += 1
            return [{"code": "BKPERSIST", "ready": True, "signal_now": False, "breakdown_now": False}]

    monkeypatch.setattr(sector_tracker, "_store", lambda network_enabled=False: Store())
    monkeypatch.setattr(sector_tracker.settings, "market_data_cache_path", str(tmp_path / "market"))
    sector_tracker._clear_scan_cache()

    first = sector_tracker.scan(period="5m")
    with sector_tracker._scan_cache_lock:
        sector_tracker._scan_cache.clear()
    second = sector_tracker.scan(period="5m")

    assert first == second
    assert Store.calls == 1
    sector_tracker._clear_scan_cache()


def test_sector_refresh_job_reports_incremental_progress(monkeypatch) -> None:
    class Store:
        @staticmethod
        def refresh_catalog() -> list[dict[str, object]]:
            return [{"code": "GLZQ01", "name": "测试板块", "kind": "watchlist", "change_pct": 1.0}]

        @staticmethod
        def refresh_many(sectors, period, limit, on_progress):  # type: ignore[no-untyped-def]
            assert len(sectors) == 1
            on_progress({"event": "planned", "total": 2})
            on_progress({"event": "completed", "item": "000001.SZ", "kind": "member"})
            on_progress({"event": "failed", "item": "GLZQ01", "kind": "sector"})
            return {"completed": [], "failed": [{"code": "GLZQ01"}]}

    monkeypatch.setattr(sector_tracker, "_store", lambda network_enabled=False: Store())
    job_id = "test-job"
    sector_tracker._refresh_jobs[job_id] = {
        "job_id": job_id,
        "status": "queued",
        "done": 0,
        "total": 0,
        "failed": 0,
    }

    sector_tracker._run_refresh_job(
        job_id,
        sector_tracker.RefreshRequest(allow_network=True, kind="all", period="15m", bar_limit=480),
    )

    job = sector_tracker._refresh_jobs.pop(job_id)
    assert job["status"] == "completed"
    assert job["done"] == 2
    assert job["total"] == 2
    assert job["failed"] == 1
    assert job["current"] == "同步完成"


def test_unknown_sector_refresh_job_returns_not_found() -> None:
    response = TestClient(app).get("/sector-tracker/refresh/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "refresh job not found"


def test_sector_selection_requires_explicit_network_permission() -> None:
    response = TestClient(app).post(
        "/sector-tracker/select",
        json={"allow_network": False, "code": "BKTEST"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "sector selection requires allow_network=true"


def test_sector_tracker_accepts_all_tracking_periods() -> None:
    client = TestClient(app)

    assert all(client.get(f"/sector-tracker/scan?period={period}").status_code == 200 for period in ["5m", "15m", "30m", "60m", "day", "week"])


def test_sector_tracker_rejects_unsupported_period() -> None:
    response = TestClient(app).get("/sector-tracker/scan?period=1m")

    assert response.status_code == 400
    assert response.json()["detail"] == "sector tracker supports 5m/15m/30m/60m/day/week bars"


def test_refresh_job_syncs_every_period_with_period_specific_limits(monkeypatch) -> None:
    class RecordingStore:
        calls: list[tuple[str, int]] = []

        @staticmethod
        def refresh_catalog() -> list[dict[str, object]]:
            return [{"code": "BKTEST", "name": "测试板块", "kind": "watchlist"}]

        @classmethod
        def refresh_many(cls, sectors, period, limit, on_progress):
            cls.calls.append((period, limit))
            return {"completed": ["BKTEST"], "failed": []}

    monkeypatch.setattr(sector_tracker, "_store", lambda network_enabled=False: RecordingStore())
    job_id = "all-periods-test"
    sector_tracker._refresh_jobs[job_id] = {"status": "queued", "done": 0, "total": 0, "failed": 0}

    sector_tracker._run_refresh_job(
        job_id,
        sector_tracker.RefreshRequest(allow_network=True, all_periods=True),
    )

    assert RecordingStore.calls == list(sector_tracker.SYNC_PERIOD_LIMITS.items())
    assert sector_tracker._refresh_jobs[job_id]["status"] == "completed"


def test_sector_selection_refreshes_board_history_with_requested_limit(tmp_path) -> None:
    class SectorProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, int]] = []

        def get_bars(self, code: str, period: str, limit: int) -> list[dict[str, object]]:
            self.calls.append((code, period, limit))
            return _bars([10.0] * limit)

    class GuolianProvider:
        @staticmethod
        def get_constituents(name: str, kind: str) -> list[dict[str, object]]:
            return []

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {}

    provider = SectorProvider()
    store = SectorTrackerStore(tmp_path, provider, GuolianProvider(), StockProvider())  # type: ignore[arg-type]

    result = store.refresh_sector_members(
        {"code": "BKTEST", "name": "测试板块", "kind": "industry"},
        limit=600,
    )

    assert provider.calls == [("BKTEST", "15m", 600)]
    assert result["board_bars"] == 600
    assert len(store.read_bars("BKTEST")) == 600


def test_remote_catalog_falls_back_to_stale_cache_when_refresh_fails(tmp_path, monkeypatch) -> None:
    class FailingProvider:
        called = False

        @staticmethod
        def get_catalog() -> list[dict[str, object]]:
            FailingProvider.called = True
            raise RuntimeError("network unavailable")

    store = SectorTrackerStore(tmp_path, FailingProvider(), object(), object())  # type: ignore[arg-type]
    cache_path = tmp_path / "eastmoney_catalog.json"
    store._write_json(cache_path, {"sectors": [{"code": "BK0474", "name": "保险Ⅱ", "kind": "industry"}]})
    monkeypatch.setattr(sector_store_module.time, "time", lambda: cache_path.stat().st_mtime + 7200)

    rows = store.search_remote_catalog("保险")

    assert [row["name"] for row in rows] == ["保险Ⅱ"]
    assert FailingProvider.called is False


def test_member_history_keeps_tencent_when_ma_history_is_sufficient(tmp_path) -> None:
    class StockProvider:
        @staticmethod
        def get_minute_bars(symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            return [{**row, "source": "tencent"} for row in _indexed_bars([10.0] * 100)]

    class FallbackProvider:
        called = False

        @classmethod
        def get_minute_bars(cls, symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            cls.called = True
            return [{**row, "source": "sina"} for row in _indexed_bars([10.0] * 600)]

    store = SectorTrackerStore(tmp_path, object(), object(), StockProvider(), FallbackProvider())  # type: ignore[arg-type]

    rows = store._get_member_bars("000001.SZ", "5m", 600)

    assert len(rows) == 100
    assert rows[-1]["source"] == "tencent"
    assert FallbackProvider.called is False


def test_member_weekly_history_uses_tencent_native_week_bars(tmp_path) -> None:
    class StockProvider:
        calls: list[tuple[str, str, int]] = []

        @classmethod
        def get_period_bars(cls, symbol: str, period: str, limit: int):
            cls.calls.append((symbol, period, limit))
            return [Bar(symbol=symbol, trade_date=date(2026, 7, 17), open=10, high=11, low=9, close=10.5, volume=100)]

    store = SectorTrackerStore(tmp_path, object(), object(), StockProvider())  # type: ignore[arg-type]

    rows = store._get_member_bars("000001.SZ", "week", 250)

    assert StockProvider.calls == [("000001.SZ", "week", 250)]
    assert rows[0]["trade_date"] == "2026-07-17"
    assert rows[0]["close"] == 10.5


def test_eastmoney_sector_week_uses_klt_102(monkeypatch) -> None:
    provider = EastmoneySectorProvider(EastmoneySectorConfig(enabled=True))
    requested_url = ""

    def fake_get_json(url: str):
        nonlocal requested_url
        requested_url = url
        return {"data": {"name": "测试板块", "klines": []}}

    monkeypatch.setattr(provider, "_get_json", fake_get_json)

    provider.get_bars("BKTEST", period="week", limit=250)

    assert "klt=102" in requested_url


def test_eastmoney_constituents_use_available_delay_endpoint(monkeypatch) -> None:
    provider = EastmoneySectorProvider(EastmoneySectorConfig(enabled=True))
    requested_url = ""

    def fake_get_json(url: str):
        nonlocal requested_url
        requested_url = url
        return {"data": {"total": 0, "diff": []}}

    monkeypatch.setattr(provider, "_get_json", fake_get_json)

    provider.get_constituents("BK0474")

    assert requested_url.startswith("https://push2delay.eastmoney.com/")


def test_sina_minute_payload_parses_original_15m_bars() -> None:
    payload = 'var _data=([{"day":"2026-07-16 15:00:00","open":"10.1","high":"10.3","low":"10.0","close":"10.2","volume":"1234","amount":"5678.9"}]);'

    rows = _parse_payload(payload, "000001.SZ")

    assert rows == [{
        "symbol": "000001.SZ",
        "trade_date": "2026-07-16 15:00:00",
        "open": 10.1,
        "high": 10.3,
        "low": 10.0,
        "close": 10.2,
        "volume": 1234,
        "amount": 5678.9,
        "source": "sina",
    }]


def test_sina_minute_provider_formats_beijing_symbols() -> None:
    assert _sina_symbol("920476.BJ") == "bj920476"


def test_sector_selection_synthesizes_board_when_native_history_fails(tmp_path) -> None:
    class SectorProvider:
        @staticmethod
        def get_bars(code: str, period: str, limit: int) -> list[dict[str, object]]:
            raise RuntimeError("blocked")

    class GuolianProvider:
        @staticmethod
        def get_constituents(name: str, kind: str) -> list[dict[str, object]]:
            return [{"symbol": "000001.SZ", "code": "000001", "name": "测试股"}]

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {}

        @staticmethod
        def get_minute_bars(symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            return []

    class FallbackProvider:
        @staticmethod
        def get_minute_bars(symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            return _indexed_bars([10.0] * limit)

    store = SectorTrackerStore(  # type: ignore[arg-type]
        tmp_path,
        SectorProvider(),
        GuolianProvider(),
        StockProvider(),
        FallbackProvider(),
    )

    result = store.refresh_sector_members(
        {"code": "BKTEST", "name": "测试板块", "kind": "industry"},
        limit=600,
    )

    assert result["board_source"] == "member_equal_weight"
    assert result["board_bars"] == 600
    assert len(store.read_member_bars("000001.SZ")) == 600


def test_watchlist_refresh_downloads_shared_member_once_per_period(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        @staticmethod
        def get_constituents(name: str, kind: str) -> list[dict[str, object]]:
            return [{"symbol": "000001.SZ", "code": "000001", "name": "共享股"}]

    class StockProvider:
        calls = 0

        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {}

        @classmethod
        def get_minute_bars(cls, symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            cls.calls += 1
            return _indexed_bars([10.0] * limit)

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    progress: list[dict[str, object]] = []
    result = store.refresh_many(
        [
            {"code": "GLZQ01", "name": "板块一", "kind": "watchlist"},
            {"code": "GLZQ02", "name": "板块二", "kind": "watchlist"},
        ],
        period="15m",
        limit=100,
        on_progress=progress.append,
    )

    assert StockProvider.calls == 1
    assert result["completed"] == ["GLZQ01", "GLZQ02"]
    assert result["unique_members"] == 1
    assert progress[0] == {"event": "planned", "total": 3}
    assert sum(1 for row in progress if row["event"] == "completed") == 3


def test_live_snapshot_uses_batch_quotes_and_member_history(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        pass

    class StockProvider:
        calls = 0

        @classmethod
        def get_quotes(cls, symbols: list[str]) -> dict[str, dict[str, object]]:
            assert symbols == ["000001.SZ"]
            cls.calls += 1
            return {
                "000001.SZ": {
                    "latest": 11.0,
                    "change_pct": 0.02,
                    "volume": 1234,
                    "latest_time": "2026-07-17 15:00:00",
                }
            }

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "BKTEST_members.json", [{"symbol": "000001.SZ", "name": "测试股"}])
    store._write_json(tmp_path / "members" / "000001_SZ_5m.json", _bars([10.0] * 100))

    result = store.live_snapshot(
        {"code": "BKTEST", "name": "测试板块"},
        period="5m",
    )

    assert result["source"] == "tencent"
    assert StockProvider.calls == 1
    assert result["quote_time"] == "2026-07-17 15:00:00"
    assert result["board_latest"] == 110.0
    assert result["members"][0]["change_pct"] == 2.0  # type: ignore[index]


def test_live_snapshot_limits_work_to_selected_sector(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        pass

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            assert symbols == ["000001.SZ"]
            return {"000001.SZ": {"latest": 11.0, "latest_time": "2026-07-17 13:00:00"}}

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "SELECTED_members.json", [{"symbol": "000001.SZ", "name": "当前股"}])
    store._write_json(tmp_path / "OTHER_members.json", [{"symbol": "600000.SH", "name": "其他股"}])
    store._write_json(tmp_path / "members" / "000001_SZ_5m.json", _bars([10.0] * 100))
    store._write_json(tmp_path / "members" / "600000_SH_5m.json", _bars([20.0] * 100))

    result = store.live_snapshot({"code": "SELECTED", "name": "当前板块"}, period="5m")

    assert result["tracked_groups"] == 1
    assert result["universe_tracked_members"] == 1
    assert set(result["boards"]) == {"SELECTED"}
    assert [row["symbol"] for row in result["members"]] == ["000001.SZ"]


def test_live_snapshot_alert_confirms_board_trend_nearness_and_breadth(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        @staticmethod
        def get_watchlist_blocks() -> list[dict[str, object]]:
            return [{"code": "GLZQ23", "name": "测试板块", "kind": "watchlist"}]

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {
                "000001.SZ": {
                    "latest": 10.1,
                    "change_pct": 0.01,
                    "volume": 1234,
                    "latest_time": "2026-07-17 15:00:00",
                }
            }

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "GLZQ23_members.json", [{"symbol": "000001.SZ", "name": "领先股"}])
    store._write_json(tmp_path / "members" / "000001_SZ_15m.json", _bars([10.0] * 100))
    store._write_json(tmp_path / "GLZQ23_15m.json", _bars([100.0] * 100))

    result = store.live_snapshot(
        {"code": "GLZQ23", "name": "测试板块", "kind": "watchlist"},
        short_ma=77,
        long_ma=99,
    )

    alert = result["alerts"][0]
    assert alert["alert_type"] == "cross"
    assert alert["entity_type"] in {"stock", "board"}
    assert alert["direction"] == "breakout"
    assert alert["ma_window"] == 77
    assert alert["trend_confirmed"] is True
    assert len(result["alerts"]) == 4
    assert alert["board_context_ok"] is True
    assert alert["breadth_pct"] == 100.0
    assert alert["board_near_ma"] is True
    assert alert["board_near_threshold_pct"] == 1.5
    assert alert["board_atr14_pct"] == 0.0


def test_live_snapshot_alerts_when_stock_and_board_approach_ma(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        @staticmethod
        def get_watchlist_blocks() -> list[dict[str, object]]:
            return [{"code": "GLZQ23", "name": "接近板块", "kind": "watchlist"}]

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {"000001.SZ": {"latest": 9.9, "change_pct": -0.01, "volume": 1234, "latest_time": "2026-07-17 15:00:00"}}

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "GLZQ23_members.json", [{"symbol": "000001.SZ", "name": "接近股"}])
    store._write_json(tmp_path / "members" / "000001_SZ_15m.json", _bars([10.0] * 99 + [9.8]))
    store._write_json(tmp_path / "GLZQ23_15m.json", _bars([100.0] * 99 + [98.0]))

    result = store.live_snapshot({"code": "GLZQ23", "name": "接近板块", "kind": "watchlist"})
    near_alerts = [row for row in result["alerts"] if row["alert_type"] == "near"]

    assert result["near_threshold_pct"] == 1.5
    assert {row["entity_type"] for row in near_alerts} == {"stock", "board"}
    assert all(row["direction"] == "breakout" for row in near_alerts)
    assert all(abs(float(row["distance_pct"])) <= 1.5 for row in near_alerts)


def test_live_snapshot_alerts_when_countertrend_cross_becomes_confirmed(tmp_path) -> None:
    class SectorProvider:
        pass

    class GuolianProvider:
        @staticmethod
        def get_watchlist_blocks() -> list[dict[str, object]]:
            return [{"code": "GLZQ23", "name": "反抽板块", "kind": "watchlist"}]

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {"000001.SZ": {"latest": 19.0, "change_pct": 0.01, "volume": 1234, "latest_time": "2026-07-17 15:00:00"}}

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]
    store._write_json(tmp_path / "GLZQ23_members.json", [{"symbol": "000001.SZ", "name": "反抽股"}])
    store._write_json(tmp_path / "members" / "000001_SZ_15m.json", _bars([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 17.0, 18.0]))

    result = store.live_snapshot({"code": "GLZQ23", "name": "反抽板块", "kind": "watchlist"}, short_ma=3, long_ma=5)
    confirm_alerts = [row for row in result["alerts"] if row["alert_type"] == "confirm" and row["entity_type"] == "stock"]

    assert {row["ma_window"] for row in confirm_alerts} == {3, 5}
    assert all(row["confirmation_kind"] == "rebound" for row in confirm_alerts)


def test_sector_tracker_scan_reads_guolian_watchlist_catalog(monkeypatch, tmp_path) -> None:
    market_root = tmp_path / "market"
    cache_root = tmp_path / "sector_tracker"
    cache_root.mkdir()
    _write_watchlist_group(tmp_path / "cloud_store", "测试板块")
    (cache_root / "GLZQ23_15m.json").write_text(json.dumps(_bars([10.0] * 100 + [11.0])), encoding="utf-8")
    monkeypatch.setattr(sector_tracker.settings, "market_data_cache_path", str(market_root))
    monkeypatch.setattr(sector_tracker.settings, "guolian_block_path", str(tmp_path / "BlockUpdate"))
    monkeypatch.setattr(sector_tracker.settings, "guolian_watchlist_path", str(tmp_path / "cloud_store"))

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


def test_guolian_block_provider_maps_eastmoney_media_alias(tmp_path) -> None:
    path = tmp_path / "block_industry.ini"
    path.write_bytes(
        "[BLOCK_NAME_MAP_TABLE]\nC6CD=数字媒体\n[BLOCK_STOCK_CONTEXT]\nC6CD=33:300133,17:600088,\n".encode("gbk")
    )
    provider = GuolianBlockProvider(GuolianBlockConfig(tmp_path))

    rows = provider.get_constituents("影视动漫制作", "industry")

    assert [row["symbol"] for row in rows] == ["300133.SZ", "600088.SH"]


def test_guolian_block_provider_reads_all_self_selected_groups(tmp_path) -> None:
    _write_watchlist_group(tmp_path / "cloud_store")
    provider = GuolianBlockProvider(GuolianBlockConfig(tmp_path / "BlockUpdate", tmp_path / "cloud_store"))

    rows = provider.get_watchlist_blocks()

    assert [(row["code"], row["name"], row["member_count"]) for row in rows] == [("GLZQ23", "我的板块", 2)]
    assert [row["symbol"] for row in provider.get_constituents("我的板块", "watchlist")] == ["000001.SZ", "600000.SH"]


def test_guolian_block_provider_adds_combined_bank_tracking_group(tmp_path) -> None:
    _write_watchlist_group(tmp_path / "cloud_store")
    block_root = tmp_path / "BlockUpdate"
    block_root.mkdir()
    (block_root / "block_industry.ini").write_bytes(
        (
            "[BLOCK_NAME_MAP_TABLE]\n"
            "A001=农商行\nA002=城商行\nA003=股份制银行\nA004=国有大型银行\n"
            "[BLOCK_STOCK_CONTEXT]\n"
            "A001=33:002839,\nA002=17:601009,\nA003=33:000001,\nA004=17:601398,\n"
        ).encode("gbk")
    )
    provider = GuolianBlockProvider(GuolianBlockConfig(block_root, tmp_path / "cloud_store"))

    rows = provider.get_watchlist_blocks()
    bank = next(row for row in rows if row["code"] == "GLBANK")

    assert bank["name"] == "银行"
    assert bank["member_count"] == 4
    assert [row["symbol"] for row in provider.get_constituents("银行", "watchlist")] == [
        "002839.SZ",
        "601009.SH",
        "000001.SZ",
        "601398.SH",
    ]


def test_leading_members_trigger_sector_prestart() -> None:
    board_bars = _bars([10.0] * 99 + [9.95, 9.94])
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


def test_historical_leader_is_attributed_before_board_breakout() -> None:
    board_bars = _indexed_bars([10.0] * 120 + [10.5] + [10.6] * 10)
    stock_bars = _indexed_bars([10.0] * 114 + [10.5] * 7 + [11.0] * 10)
    member_rows = [{"symbol": "000001.SZ", "name": "提前突破股", "change_pct": 8.0}]

    result = scan_leading_members(
        board_bars,
        member_rows,
        {"000001.SZ": stock_bars},
        short_ma=77,
        long_ma=99,
    )

    assert result["leader_lookback_bars"] == 480
    assert result["historical_leading_count"] == 1
    leader = result["historical_leaders"][0]
    assert leader["lead_bars"] == 6
    assert leader["excess_return_pct"] > 3.0
    assert leader["stock_breakout_at"] == "114"
    assert leader["board_breakout_at"] == "120"


def test_15m_historical_leader_lookback_keeps_ten_trading_days() -> None:
    assert historical_leader_lookback_bars("15m") == 160


def test_each_period_keeps_ten_trading_days_of_leader_history() -> None:
    assert {period: historical_leader_lookback_bars(period) for period in ["5m", "15m", "30m", "60m", "day", "week"]} == {
        "5m": 480,
        "15m": 160,
        "30m": 80,
        "60m": 40,
        "day": 10,
        "week": 10,
    }


def test_eastmoney_sector_constituents_map_market_symbols(monkeypatch) -> None:
    provider = EastmoneySectorProvider(EastmoneySectorConfig(enabled=True))
    monkeypatch.setattr(
        provider,
        "_get_json",
        lambda _url: {
            "data": {
                "total": 3,
                "diff": [
                    {"f12": "600001", "f13": 1, "f14": "沪市股", "f2": 10.0, "f3": 1.2, "f5": 100},
                    {"f12": "300001", "f13": 0, "f14": "深市股", "f2": 20.0, "f3": -0.5, "f5": 200},
                    {"f12": "920001", "f13": 0, "f14": "北交股", "f2": 30.0, "f3": 0.1, "f5": 300},
                ],
            }
        },
    )

    rows = provider.get_constituents("BK1106")

    assert [row["symbol"] for row in rows] == ["600001.SH", "300001.SZ", "920001.BJ"]
    assert rows[0]["name"] == "沪市股"


def test_custom_sector_can_be_removed_and_added_again(tmp_path) -> None:
    class SectorProvider:
        @staticmethod
        def get_catalog() -> list[dict[str, object]]:
            return [{"code": "BK1106", "name": "创新药", "kind": "concept", "change_pct": 1.0}]

        @staticmethod
        def get_constituents(code: str) -> list[dict[str, object]]:
            assert code == "BK1106"
            return [{"symbol": "600001.SH", "code": "600001", "name": "测试股"}]

        @staticmethod
        def get_bars(code: str, period: str, limit: int) -> list[dict[str, object]]:
            assert (code, period) == ("BK1106", "15m")
            return _indexed_bars([10.0] * limit)

    class GuolianProvider:
        @staticmethod
        def get_watchlist_blocks() -> list[dict[str, object]]:
            return []

    class StockProvider:
        @staticmethod
        def get_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
            return {symbol: {"name": "测试股", "latest": 10.0, "change_pct": 0.01, "volume": 100} for symbol in symbols}

        @staticmethod
        def get_minute_bars(symbol: str, period: str, limit: int) -> list[dict[str, object]]:
            return _indexed_bars([10.0] * limit)

    store = SectorTrackerStore(tmp_path, SectorProvider(), GuolianProvider(), StockProvider())  # type: ignore[arg-type]

    store.add_custom_sector("BK1106", limit=100, max_member_bars=1)
    assert [row["code"] for row in store.read_catalog()] == ["BK1106"]
    assert store.remove_custom_sector("BK1106") is True
    assert store.read_catalog() == []

    store.add_custom_sector("BK1106", limit=100, max_member_bars=1)
    assert [row["name"] for row in store.read_catalog()] == ["创新药"]


def test_custom_sector_bulk_refresh_requests_all_constituents(tmp_path) -> None:
    class RecordingStore(SectorTrackerStore):
        requested_member_limits: list[int] = []

        def refresh_sector_members(
            self,
            sector: dict[str, object],
            period: str = "15m",
            limit: int = 180,
            max_member_bars: int = 30,
        ) -> dict[str, object]:
            self.requested_member_limits.append(max_member_bars)
            return {}

    store = RecordingStore(tmp_path, object(), object(), object())  # type: ignore[arg-type]

    result = store.refresh_many(
        [{"code": "BK1106", "name": "创新药", "kind": "concept", "source": "eastmoney_custom"}],
        period="5m",
        limit=600,
    )

    assert result["completed"] == ["BK1106"]
    assert store.requested_member_limits == [200]
