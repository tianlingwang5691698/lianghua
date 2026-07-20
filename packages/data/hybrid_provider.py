from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


class MinuteProvider(Protocol):
    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        ...


class QuoteProvider(Protocol):
    def get_quote(self, symbol: str) -> dict[str, object]:
        ...


@dataclass(frozen=True)
class HybridMarketDataConfig:
    enabled: bool = False


class HybridMarketDataProvider(MarketDataProvider):
    def __init__(
        self,
        config: HybridMarketDataConfig | None = None,
        *,
        daily_providers: list[MarketDataProvider] | None = None,
        minute_providers: list[MinuteProvider] | None = None,
        quote_provider: QuoteProvider | None = None,
    ) -> None:
        self.config = config or HybridMarketDataConfig()
        self.daily_providers = daily_providers or []
        self.minute_providers = minute_providers or []
        self.quote_provider = quote_provider

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        if not self.config.enabled:
            return []
        for provider in self.daily_providers:
            try:
                rows = provider.get_bars(symbol=symbol, start=start, end=end)
            except Exception:
                continue
            if rows:
                return rows
        return []

    def get_period_bars(
        self,
        symbol: str,
        period: str,
        limit: int = 2000,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Bar]:
        if not self.config.enabled:
            return []
        for provider in self.daily_providers:
            method = getattr(provider, "get_period_bars", None)
            if not callable(method):
                continue
            try:
                rows = method(symbol=symbol, period=period, limit=limit, start=start, end=end)
            except Exception:
                continue
            if rows:
                return rows
        return []

    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        for provider in self.minute_providers:
            try:
                rows = provider.get_minute_bars(symbol=symbol, period=period, limit=limit)
            except Exception:
                continue
            if rows:
                return rows
        return []

    def get_quote(self, symbol: str) -> dict[str, object]:
        if not self.config.enabled or self.quote_provider is None:
            return {}
        try:
            quote = self.quote_provider.get_quote(symbol)
        except Exception:
            return {}
        if not quote:
            return {}
        return {**quote, "source": f"hybrid:{quote.get('source', 'unknown')}"}

    def diagnostics(self, symbol: str = "000001.SZ") -> dict[str, Any]:
        if not self.config.enabled:
            return {"status": "disabled", "message": "hybrid disabled"}
        daily_rows = len(self.get_bars(symbol, None, None)[-1:])
        minute_rows = len(self.get_minute_bars(symbol, "1", 1))
        quote = self.get_quote(symbol)
        return {
            "status": "ok" if daily_rows or minute_rows or quote else "empty",
            "daily_rows": daily_rows,
            "minute_rows": minute_rows,
            "quote_source": quote.get("source"),
        }
