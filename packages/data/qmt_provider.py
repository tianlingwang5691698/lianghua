from dataclasses import dataclass
from datetime import date

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


@dataclass(frozen=True)
class QmtMarketDataConfig:
    account_id: str = ""
    client_path: str = ""
    enabled: bool = False


class QmtMarketDataProvider(MarketDataProvider):
    def __init__(self, config: QmtMarketDataConfig | None = None) -> None:
        self.config = config or QmtMarketDataConfig()

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        if not self.config.enabled:
            return []
        raise NotImplementedError("qmt market data adapter not implemented")

    def get_realtime_quote(self, symbol: str) -> dict[str, object]:
        if not self.config.enabled:
            return {}
        raise NotImplementedError("qmt realtime quote adapter not implemented")

    def is_configured(self) -> bool:
        return bool(self.config.account_id and self.config.client_path)
