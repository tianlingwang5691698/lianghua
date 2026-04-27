from abc import ABC, abstractmethod
from datetime import date

from packages.core.entities import Bar


class MarketDataProvider(ABC):
    @abstractmethod
    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        raise NotImplementedError
