from dataclasses import dataclass
from datetime import date

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


@dataclass(frozen=True)
class TushareConfig:
    token: str = ""
    enabled: bool = False


class TushareProvider(MarketDataProvider):
    def __init__(self, config: TushareConfig | None = None) -> None:
        self.config = config or TushareConfig()

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        if not self.config.enabled:
            return []
        raise NotImplementedError("tushare provider not implemented")
