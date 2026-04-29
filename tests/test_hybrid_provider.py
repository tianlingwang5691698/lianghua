from datetime import date

from packages.core.entities import Bar
from packages.data.hybrid_provider import HybridMarketDataConfig, HybridMarketDataProvider


def test_hybrid_provider_returns_empty_when_disabled() -> None:
    provider = HybridMarketDataProvider(HybridMarketDataConfig(enabled=False), daily_providers=[FailingDaily()])

    assert provider.get_bars("000001.SZ") == []


def test_hybrid_provider_falls_back_to_next_daily_provider() -> None:
    provider = HybridMarketDataProvider(
        HybridMarketDataConfig(enabled=True),
        daily_providers=[FailingDaily(), StaticDaily()],
    )

    rows = provider.get_bars("000001.SZ")

    assert len(rows) == 1
    assert rows[0].close == 11.0


def test_hybrid_provider_uses_first_available_minute_provider() -> None:
    provider = HybridMarketDataProvider(
        HybridMarketDataConfig(enabled=True),
        minute_providers=[FailingMinute(), StaticMinute()],
    )

    rows = provider.get_minute_bars("000001.SZ", "5", 10)

    assert rows == [{"symbol": "000001.SZ", "trade_date": "2026-04-29 10:00", "close": 11.0}]


def test_hybrid_provider_maps_quote_source() -> None:
    provider = HybridMarketDataProvider(
        HybridMarketDataConfig(enabled=True),
        quote_provider=StaticQuote(),
    )

    quote = provider.get_quote("000001.SZ")

    assert quote["latest"] == 11.52
    assert quote["source"] == "hybrid:eastmoney"


class FailingDaily:
    def get_bars(self, *args, **kwargs):
        raise RuntimeError("daily down")


class StaticDaily:
    def get_bars(self, *args, **kwargs):
        return [
            Bar(
                symbol="000001.SZ",
                trade_date=date(2026, 1, 1),
                open=10.0,
                high=12.0,
                low=9.0,
                close=11.0,
                volume=100,
            )
        ]


class FailingMinute:
    def get_minute_bars(self, *args, **kwargs):
        raise RuntimeError("minute down")


class StaticMinute:
    def get_minute_bars(self, *args, **kwargs):
        return [{"symbol": "000001.SZ", "trade_date": "2026-04-29 10:00", "close": 11.0}]


class StaticQuote:
    def get_quote(self, *args, **kwargs):
        return {"latest": 11.52, "source": "eastmoney"}
