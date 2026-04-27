from datetime import date
from pathlib import Path

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider
from packages.data.csv_loader import load_bars_from_csv


class CsvMarketDataProvider(MarketDataProvider):
    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        path = self.data_dir / f"{symbol}.csv"
        if not path.exists() and "." in symbol:
            path = self.data_dir / f"{symbol.split('.', maxsplit=1)[0]}.csv"
        bars = load_bars_from_csv(path)
        return [bar for bar in bars if self._matches(bar, symbol, start, end)]

    @staticmethod
    def _matches(bar: Bar, symbol: str, start: date | None, end: date | None) -> bool:
        if bar.symbol != symbol and not bar.symbol.startswith(f"{symbol}."):
            return False
        if start is not None and bar.trade_date < start:
            return False
        if end is not None and bar.trade_date > end:
            return False
        return True
