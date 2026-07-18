import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import data
from app.core.database import get_db
from app.main import app
from app.models import AuditLogRecord, Base


def _override_db() -> Session:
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
    return session


def test_data_status_endpoint() -> None:
    response = TestClient(app).get("/data/status")

    assert response.status_code == 200
    assert response.json()["provider"] == "csv"
    assert response.json()["live"] is False
    assert response.json()["real_market_enabled"] is False
    assert response.json()["akshare_enabled"] is False
    assert response.json()["eastmoney_enabled"] is False
    assert response.json()["hybrid_market_enabled"] is False
    assert response.json()["market_data_live_quote_enabled"] is False
    assert response.json()["market_data_live_quote_timeout"] == 2.0
    assert "akshare_installed" in response.json()
    assert response.json()["ready_for_real_market"] is False
    assert response.json()["tushare_enabled"] is False
    assert response.json()["tushare_token_set"] is False


def test_data_providers_endpoint_lists_production_candidates() -> None:
    response = TestClient(app).get("/data/providers")

    assert response.status_code == 200
    rows = response.json()
    assert any(row["id"] == "hybrid" and row["role"] == "混合行情编排" for row in rows)
    assert any(row["id"] == "akshare" and row["stability"] == "medium" for row in rows)
    assert any(row["id"] == "eastmoney" and row["role"] == "直连行情源" for row in rows)
    assert any(row["id"] == "tushare" and row["stability"] == "high" for row in rows)
    assert any(row["id"] == "qmt" and row["stability"] == "high" for row in rows)
    qmt = next(row for row in rows if row["id"] == "qmt")
    hybrid = next(row for row in rows if row["id"] == "hybrid")
    assert qmt["priority"] == 1
    assert hybrid["priority"] == 1
    assert hybrid["enabled"] is False
    assert qmt["realtime_fit"] == "primary"
    tushare = next(row for row in rows if row["id"] == "tushare")
    assert tushare["realtime_fit"] == "research"
    assert tushare["enabled"] is False
    assert tushare["configured"] is False


def test_data_capabilities_endpoint_lists_connected_and_missing_parts() -> None:
    response = TestClient(app).get("/data/capabilities")

    assert response.status_code == 200
    rows = response.json()
    qmt = next(row for row in rows if row["id"] == "qmt")
    hybrid = next(row for row in rows if row["id"] == "hybrid")
    akshare = next(row for row in rows if row["id"] == "akshare")
    eastmoney = next(row for row in rows if row["id"] == "eastmoney")
    assert "东方财富实时报价" in hybrid["available"]
    assert "真实五档未接入" in qmt["not_connected"]
    assert "A股日K" in akshare["available"]
    assert "A股分钟K" in eastmoney["available"]


def test_data_bars_endpoint_reads_csv() -> None:
    response = TestClient(app).get("/data/bars?symbol=000001.SZ&limit=2")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert rows[0]["symbol"] == "000001.SZ"
    assert rows[0]["trade_date"] == "2026-01-04"
    assert "amount" in rows[0]
    assert rows[1]["close"] == 13.0


def test_data_bars_reuses_sector_tracker_member_cache(monkeypatch, tmp_path) -> None:
    market_cache = tmp_path / "market"
    member_cache = tmp_path / "sector_tracker" / "members"
    member_cache.mkdir(parents=True)
    rows = [
        {
            "symbol": "301217.SZ",
            "trade_date": "2026-07-17 14:45:00",
            "open": 10.0,
            "high": 10.5,
            "low": 9.9,
            "close": 10.3,
            "volume": 1000,
        }
    ]
    (member_cache / "301217_SZ_15m.json").write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(market_cache))

    response = TestClient(app).get("/data/bars?symbol=301217.SZ&period=15m&limit=600")

    assert response.status_code == 200
    assert response.json() == rows


def test_data_bars_reuses_sector_tracker_daily_member_cache(monkeypatch, tmp_path) -> None:
    market_cache = tmp_path / "market"
    member_cache = tmp_path / "sector_tracker" / "members"
    member_cache.mkdir(parents=True)
    rows = [
        {
            "symbol": "301217.SZ",
            "trade_date": "2026-07-17",
            "open": 10.0,
            "high": 10.5,
            "low": 9.9,
            "close": 10.3,
            "volume": 1000,
        }
    ]
    (member_cache / "301217_SZ_day.json").write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(market_cache))

    response = TestClient(app).get("/data/bars?symbol=301217.SZ&period=day&limit=600")

    assert response.status_code == 200
    assert response.json() == rows


def test_data_bars_merges_newer_sector_tracker_cache(monkeypatch, tmp_path) -> None:
    market_cache = tmp_path / "market"
    member_cache = tmp_path / "sector_tracker" / "members"
    market_cache.mkdir(parents=True)
    member_cache.mkdir(parents=True)
    older = [{"symbol": "301217.SZ", "trade_date": "2026-07-16", "open": 10.0, "high": 10.0, "low": 10.0, "close": 10.0, "volume": 1000}]
    newer = [{"symbol": "301217.SZ", "trade_date": "2026-07-17", "open": 10.0, "high": 10.5, "low": 9.9, "close": 10.3, "volume": 1200}]
    (market_cache / "301217_SZ_day.json").write_text(json.dumps(older), encoding="utf-8")
    (member_cache / "301217_SZ_day.json").write_text(json.dumps(newer), encoding="utf-8")
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(market_cache))

    response = TestClient(app).get("/data/bars?symbol=301217.SZ&period=day&limit=600")

    assert response.status_code == 200
    assert [row["trade_date"] for row in response.json()] == ["2026-07-16", "2026-07-17"]


def test_data_bars_endpoint_aggregates_weekly_csv() -> None:
    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=week&limit=2")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert rows[0]["open"] == 10.0
    assert rows[0]["high"] == 12.0
    assert rows[0]["low"] == 8.0
    assert rows[0]["close"] == 12.0
    assert rows[0]["volume"] == 40000


def test_data_symbols_endpoint_reads_csv_symbols() -> None:
    response = TestClient(app).get("/data/symbols")

    assert response.status_code == 200
    assert {"symbol": "000001.SZ", "name": "平安银行", "source": "csv"} in response.json()


def test_data_symbols_endpoint_returns_akshare_watchlist(monkeypatch) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "akshare")
    monkeypatch.setattr(data.settings, "akshare_enabled", True)

    response = TestClient(app).get("/data/symbols")

    assert response.status_code == 200
    assert {"symbol": "600519.SH", "name": "贵州茅台", "source": "akshare"} in response.json()


def test_data_symbols_endpoint_returns_eastmoney_watchlist(monkeypatch) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "eastmoney")
    monkeypatch.setattr(data.settings, "eastmoney_enabled", True)

    response = TestClient(app).get("/data/symbols")

    assert response.status_code == 200
    assert {"symbol": "600519.SH", "name": "贵州茅台", "source": "eastmoney"} in response.json()


def test_data_symbols_endpoint_returns_hybrid_watchlist(monkeypatch) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)

    response = TestClient(app).get("/data/symbols")

    assert response.status_code == 200
    assert {"symbol": "600519.SH", "name": "贵州茅台", "source": "hybrid"} in response.json()


def test_market_monitor_endpoint_returns_indices_and_theme_groups() -> None:
    response = TestClient(app).get("/data/market-monitor")

    assert response.status_code == 200
    rows = response.json()
    assert rows[0]["id"] == "indices"
    assert rows[0]["name"] == "沪深主要指数"
    assert rows[0]["code"] == "INDEX"
    assert any(row["id"] == "ai" for row in rows)
    ai_group = next(row for row in rows if row["id"] == "ai")
    assert ai_group["description"] == "算力、服务器、国产芯片、AI应用"
    assert next(row for row in ai_group["symbols"] if row["symbol"] == "688256.SH")["leader"] is True
    ev_group = next(row for row in rows if row["id"] == "china_ev_leaders")
    byd = next(row for row in ev_group["symbols"] if row["symbol"] == "002594.SZ")
    assert byd["name"] == "比亚迪"
    assert byd["source"] == "csv"
    assert byd["leader"] is True
    assert set(byd["quote"]) == {"latest", "change_pct", "volume", "source", "latest_date"}


def test_market_monitor_endpoint_uses_live_quotes_when_enabled(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_live_quote_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))
    monkeypatch.setattr(data, "_live_symbol_quotes", lambda symbols: {
        "000001.SH": {
            "latest": 4112.16,
            "change_pct": 0.0011,
            "volume": 656912728,
            "source": "hybrid:tencent",
            "latest_date": "2026-04-30",
        }
    })

    response = TestClient(app).get("/data/market-monitor")

    assert response.status_code == 200
    index_group = response.json()[0]
    sh_index = next(row for row in index_group["symbols"] if row["symbol"] == "000001.SH")
    assert sh_index["quote"]["latest"] == 4112.16
    assert sh_index["quote"]["source"] == "hybrid:tencent"


def test_cache_status_endpoint_reports_cached_symbols(monkeypatch, tmp_path) -> None:
    cache_file = tmp_path / "000001_SZ_day.json"
    cache_file.write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-01-05","open":13.0,"high":13.0,"low":13.0,"close":13.0,"volume":10000}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))

    response = TestClient(app).get("/data/cache/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ready"] >= 1
    cached = next(row for row in payload["symbols"] if row["symbol"] == "000001.SZ")
    assert cached["cached"] is True
    assert cached["rows"] == 1
    assert cached["first_date"] == "2026-01-05"
    assert cached["latest_date"] == "2026-01-05"
    assert cached["latest_close"] == 13.0


def test_cache_warm_blocks_network_without_explicit_allow(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))

    response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "akshare"})

    assert response.status_code == 400


def test_cache_warm_blocks_eastmoney_without_explicit_allow(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))

    response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "eastmoney"})

    assert response.status_code == 400


def test_cache_warm_blocks_hybrid_without_explicit_allow(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))

    response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "hybrid"})

    assert response.status_code == 400


def test_cache_warm_accepts_csv_provider(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))
    session = _override_db()

    try:
        response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "csv"})

        assert response.status_code == 200
        assert response.json()["result"]["rows"] == 5
        assert response.json()["result"]["start"] == "2026-01-01"
        assert response.json()["result"]["end"] == "2026-01-05"
        assert (tmp_path / "000001_SZ_day.json").exists()
        record = session.query(AuditLogRecord).one()
        assert record.action == "market_cache_warm_completed"
        assert record.target_id == "000001.SZ"
        assert "provider=csv" in (record.detail or "")
        assert "rows=5" in (record.detail or "")
    finally:
        app.dependency_overrides.clear()
        session.close()


def test_cache_warm_reports_provider_failure(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))
    monkeypatch.setattr(data, "_provider_by_name", lambda *args, **kwargs: BrokenProvider())
    session = _override_db()

    try:
        response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "csv"})

        assert response.status_code == 502
        detail = response.json()["detail"]
        assert detail["status"] == "failed"
        assert detail["provider"] == "csv"
        assert detail["error_type"] == "RuntimeError"
        record = session.query(AuditLogRecord).one()
        assert record.action == "market_cache_warm_failed"
        assert record.target_id == "000001.SZ"
        assert "error_type=RuntimeError" in (record.detail or "")
    finally:
        app.dependency_overrides.clear()
        session.close()


def test_cache_warm_treats_zero_rows_as_failure(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))
    monkeypatch.setattr(data, "_provider_by_name", lambda *args, **kwargs: EmptyProvider())
    session = _override_db()

    try:
        response = TestClient(app).post("/data/cache/warm", json={"symbol": "000001.SZ", "provider": "csv"})

        assert response.status_code == 502
        detail = response.json()["detail"]
        assert detail["status"] == "failed"
        assert detail["error_type"] == "RuntimeError"
        assert detail["message"] == "provider returned no bars"
        record = session.query(AuditLogRecord).one()
        assert record.action == "market_cache_warm_failed"
        assert "provider returned no bars" in (record.detail or "")
    finally:
        app.dependency_overrides.clear()
        session.close()


def test_cache_warm_accepts_minute_period(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(tmp_path))
    monkeypatch.setattr(data, "_provider_by_name", lambda *args, **kwargs: StaticMinuteProvider())
    session = _override_db()

    try:
        response = TestClient(app).post(
            "/data/cache/warm",
            json={"symbol": "000001.SZ", "provider": "tencent", "period": "30m", "allow_network": True, "limit": 20000},
        )

        assert response.status_code == 200
        payload = response.json()
        assert payload["result"]["period"] == "30m"
        assert payload["result"]["rows"] == 482
        assert (tmp_path / "000001_SZ_30m.json").exists()
        record = session.query(AuditLogRecord).one()
        assert "period=30m" in (record.detail or "")
    finally:
        app.dependency_overrides.clear()
        session.close()


def test_data_bars_endpoint_reads_cache_on_provider_failure(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    cache_file = cache_dir / "000001_SZ_day.json"
    cache_file.write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-01-05","open":13.0,"high":13.0,"low":13.0,"close":13.0,"volume":10000}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=day&limit=1")

    assert response.status_code == 200
    assert response.json()[0]["close"] == 13.0


def test_data_bars_endpoint_rejects_short_akshare_demo_cache(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_day.json").write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-01-05","open":13.0,"high":13.0,"low":13.0,"close":13.0,"volume":10000}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_provider", "akshare")
    monkeypatch.setattr(data.settings, "akshare_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=day&limit=10")

    assert response.status_code == 200
    assert response.json() == []


def test_data_bars_endpoint_falls_back_year_from_day_cache(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_day.json").write_text(
        """
        [
          {"symbol":"000001.SZ","trade_date":"2025-12-31","open":10.0,"high":12.0,"low":9.0,"close":11.0,"volume":10000,"amount":100000.0},
          {"symbol":"000001.SZ","trade_date":"2026-01-05","open":11.0,"high":13.0,"low":8.0,"close":12.0,"volume":20000,"amount":220000.0}
        ]
        """,
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=year&limit=10")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert rows[1]["open"] == 11.0
    assert rows[1]["close"] == 12.0


def test_data_bars_endpoint_does_not_derive_lower_minute_periods(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_15m.json").write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-04-29 10:00:00","open":10.0,"high":11.0,"low":9.5,"close":10.6,"volume":900,"amount":9000.0}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=5m&limit=10")

    assert response.status_code == 200
    assert response.json() == []


def test_symbol_quote_uses_hybrid_live_quote(monkeypatch) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_live_quote_enabled", True)
    monkeypatch.setattr(data, "_live_symbol_quote", lambda symbol: {
        "latest": 11.52,
        "change_pct": 0.0052,
        "volume": 1378423,
        "source": "hybrid:eastmoney",
        "latest_date": None,
    })

    quote = data._symbol_quote("000001.SZ")

    assert quote == {
        "latest": 11.52,
        "change_pct": 0.0052,
        "volume": 1378423,
        "source": "hybrid:eastmoney",
        "latest_date": None,
    }


def test_quote_endpoint_uses_explicit_live_quote(monkeypatch) -> None:
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data, "_live_symbol_quote", lambda symbol: {
        "latest": 11.52,
        "change_pct": 0.0052,
        "volume": 1378423,
        "source": "hybrid:eastmoney",
        "latest_date": None,
    })

    response = TestClient(app).get("/data/quote?symbol=000001.SZ&live=true")

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "000001.SZ"
    assert payload["latest"] == 11.52
    assert payload["live_attempted"] is True
    assert payload["live_ok"] is True


def test_quote_endpoint_falls_back_to_cache_when_live_fails(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_day.json").write_text(
        """
        [
          {"symbol":"000001.SZ","trade_date":"2025-01-02","open":10.0,"high":11.0,"low":9.0,"close":10.5,"volume":10000,"amount":100000.0},
          {"symbol":"000001.SZ","trade_date":"2025-01-03","open":10.5,"high":12.0,"low":10.0,"close":11.0,"volume":12000,"amount":132000.0}
        ]
        """,
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_live_symbol_quote", lambda symbol: {})

    response = TestClient(app).get("/data/quote?symbol=000001.SZ&live=true")

    assert response.status_code == 200
    payload = response.json()
    assert payload["latest"] == 11.0
    assert payload["source"] == "cache"
    assert payload["live_attempted"] is True
    assert payload["live_ok"] is False


def test_symbol_quote_does_not_block_on_live_quote_by_default(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_live_quote_enabled", False)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenQuoteProvider())

    quote = data._symbol_quote("000001.SZ")

    assert quote["source"] == "none"


def test_hybrid_bars_reads_cache_before_network(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_day.json").write_text(
        '[{"symbol":"000001.SZ","trade_date":"2025-01-02","open":10.0,"high":11.0,"low":9.0,"close":10.5,"volume":10000,"amount":100000.0}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: BrokenProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=day&limit=10")

    assert response.status_code == 200
    assert response.json()[0]["close"] == 10.5


def test_hybrid_minute_bars_refreshes_short_cache(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    (cache_dir / "000001_SZ_30m.json").write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-04-30 10:00","open":10.0,"high":11.0,"low":9.0,"close":10.5,"volume":10000,"amount":100000.0}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_provider", "hybrid")
    monkeypatch.setattr(data.settings, "hybrid_market_enabled", True)
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))
    monkeypatch.setattr(data, "_market_data_provider", lambda: StaticMinuteProvider())

    response = TestClient(app).get("/data/bars?symbol=000001.SZ&period=30m&limit=20000")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 482
    assert rows[0]["trade_date"] == "2026-01-01 09:30"
    cached = data._read_cache("000001_SZ_30m.json", 20000)
    assert len(cached) == 482


def test_data_bars_quality_reports_short_cache(monkeypatch, tmp_path) -> None:
    cache_dir = tmp_path / "market"
    cache_dir.mkdir()
    cache_file = cache_dir / "000001_SZ_day.json"
    cache_file.write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-01-05","open":13.0,"high":13.0,"low":13.0,"close":13.0,"volume":10000}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(data.settings, "market_data_cache_path", str(cache_dir))

    response = TestClient(app).get("/data/bars/quality?symbol=000001.SZ&period=day")

    assert response.status_code == 200
    payload = response.json()
    assert payload["severity"] == "warning"
    assert payload["rows"] == 1
    assert payload["first_date"] == "2026-01-05"
    assert any(row["code"] == "short_history" for row in payload["issues"])


class BrokenProvider:
    def get_bars(self, *args, **kwargs):
        raise RuntimeError("provider down")


class EmptyProvider:
    def get_bars(self, *args, **kwargs):
        return []


class StaticMinuteProvider:
    def get_minute_bars(self, *args, **kwargs):
        return [
            {
                "symbol": "000001.SZ",
                "trade_date": f"2026-01-{(index // 8) + 1:02d} {9 + (index % 8):02d}:30",
                "open": 10.0,
                "high": 11.0,
                "low": 9.0,
                "close": 10.5,
                "volume": 10000,
                "amount": 100000.0,
            }
            for index in range(482)
        ]


class StaticQuoteProvider:
    def get_quote(self, *args, **kwargs):
        return {
            "latest": 11.52,
            "change_pct": 0.0052,
            "volume": 1378423,
            "source": "hybrid:eastmoney",
            "latest_date": None,
        }


class BrokenQuoteProvider:
    def get_quote(self, *args, **kwargs):
        raise RuntimeError("quote should not be called")
