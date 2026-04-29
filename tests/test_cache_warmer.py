from datetime import date
import json

from packages.core.entities import Bar
from packages.data.cache_warmer import cache_key, warm_symbol_cache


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


class FakeProvider:
    def get_bars(self, symbol, start=None, end=None):
        return [
            Bar(symbol=symbol, trade_date=date(2026, 1, 1), open=10.0, high=11.0, low=9.0, close=10.5, volume=100),
            Bar(symbol=symbol, trade_date=date(2026, 1, 2), open=11.0, high=12.0, low=10.0, close=11.5, volume=200),
        ]
