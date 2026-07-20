from datetime import date
import json

from packages.core.entities import Bar
from packages.data.cache_warmer import cache_key, warm_symbol_cache, warm_symbol_minute_cache


def test_cache_key_formats_symbol_and_period() -> None:
    assert cache_key("000001.SZ", "day") == "000001_SZ_day.json"


def test_warm_symbol_cache_writes_recent_rows(tmp_path) -> None:
    provider = FakeProvider()

    result = warm_symbol_cache(provider, "000001.SZ", tmp_path, limit=1)

    assert result["rows"] == 1
    rows = json.loads((tmp_path / "000001_SZ_day.json").read_text(encoding="utf-8"))
    assert rows == [
        {
            "symbol": "000001.SZ",
            "trade_date": "2026-01-02",
            "open": 11.0,
            "high": 12.0,
            "low": 10.0,
            "close": 11.5,
            "volume": 200,
            "amount": None,
        }
    ]


def test_warm_symbol_cache_uses_native_weekly_rows(tmp_path) -> None:
    provider = FakePeriodProvider()

    result = warm_symbol_cache(provider, "000001.SZ", tmp_path, period="week", limit=1)

    assert provider.period_calls == [("000001.SZ", "week", 1)]
    assert result["period"] == "week"
    assert result["rows"] == 1
    assert (tmp_path / "000001_SZ_week.json").exists()


def test_warm_symbol_minute_cache_merges_existing_rows(tmp_path) -> None:
    cache_file = tmp_path / "000001_SZ_30m.json"
    cache_file.write_text(
        '[{"symbol":"000001.SZ","trade_date":"2026-01-01 10:00","open":10.0,"high":11.0,"low":9.0,"close":10.5,"volume":100,"amount":1000.0}]',
        encoding="utf-8",
    )

    result = warm_symbol_minute_cache(FakeMinuteProvider(), "000001.SZ", tmp_path, period="30m", limit=20000)

    assert result["rows"] == 2
    assert result["added"] == 1
    assert result["fetched"] == 2
    rows = json.loads(cache_file.read_text(encoding="utf-8"))
    assert [row["trade_date"] for row in rows] == ["2026-01-01 10:00", "2026-01-01 10:30"]
    assert rows[0]["close"] == 10.6


class FakeProvider:
    def get_bars(self, symbol, start=None, end=None):
        return [
            Bar(symbol=symbol, trade_date=date(2026, 1, 1), open=10.0, high=11.0, low=9.0, close=10.5, volume=100),
            Bar(symbol=symbol, trade_date=date(2026, 1, 2), open=11.0, high=12.0, low=10.0, close=11.5, volume=200),
        ]


class FakePeriodProvider(FakeProvider):
    def __init__(self) -> None:
        self.period_calls: list[tuple[str, str, int]] = []

    def get_period_bars(self, symbol, period, limit=2000, start=None, end=None):
        self.period_calls.append((symbol, period, limit))
        return self.get_bars(symbol, start=start, end=end)


class FakeMinuteProvider:
    def get_minute_bars(self, symbol, period, limit=120):
        assert period == "30"
        return [
            {"symbol": symbol, "trade_date": "2026-01-01 10:00", "open": 10.1, "high": 11.1, "low": 9.1, "close": 10.6, "volume": 110, "amount": 1100.0},
            {"symbol": symbol, "trade_date": "2026-01-01 10:30", "open": 10.6, "high": 11.2, "low": 10.2, "close": 10.9, "volume": 120, "amount": 1200.0},
        ]
