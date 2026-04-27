from dataclasses import dataclass
from datetime import date, timedelta
from importlib import import_module
from typing import Any

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


@dataclass(frozen=True)
class AkShareConfig:
    enabled: bool = False
    adjust: str = ""


class AkShareProvider(MarketDataProvider):
    def __init__(self, config: AkShareConfig | None = None) -> None:
        self.config = config or AkShareConfig()

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        if not self.config.enabled:
            return []

        akshare = self._load_akshare()
        end_date = end or date.today()
        start_date = start or end_date - timedelta(days=365)
        frame = akshare.stock_zh_a_hist(
            symbol=self._normalize_symbol(symbol),
            period="daily",
            start_date=self._format_date(start_date),
            end_date=self._format_date(end_date),
            adjust=self.config.adjust,
        )

        return [
            Bar(
                symbol=self._format_symbol(symbol),
                trade_date=self._parse_date(row["日期"]),
                open=float(row["开盘"]),
                high=float(row["最高"]),
                low=float(row["最低"]),
                close=float(row["收盘"]),
                volume=int(row["成交量"]),
            )
            for _, row in frame.iterrows()
        ]

    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []

        akshare = self._load_akshare()
        frame = akshare.stock_zh_a_hist_min_em(
            symbol=self._normalize_symbol(symbol),
            period=period,
            adjust=self.config.adjust,
        )
        rows = frame.tail(limit)
        return [
            {
                "symbol": self._format_symbol(symbol),
                "trade_date": str(row["时间"]),
                "open": float(row["开盘"]),
                "high": float(row["最高"]),
                "low": float(row["最低"]),
                "close": float(row["收盘"]),
                "volume": int(row["成交量"]),
            }
            for _, row in rows.iterrows()
        ]

    @staticmethod
    def _load_akshare() -> Any:
        try:
            return import_module("akshare")
        except ModuleNotFoundError as exc:
            raise RuntimeError("akshare package not installed") from exc

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.split(".", maxsplit=1)[0]

    @staticmethod
    def _format_symbol(symbol: str) -> str:
        if "." in symbol:
            return symbol
        if symbol.startswith(("6", "9")):
            return f"{symbol}.SH"
        return f"{symbol}.SZ"

    @staticmethod
    def _format_date(value: date | None) -> str:
        return value.strftime("%Y%m%d") if value is not None else ""

    @staticmethod
    def _parse_date(value: Any) -> date:
        if hasattr(value, "date"):
            return value.date()
        text = str(value)
        if len(text) == 8 and text.isdigit():
            text = f"{text[:4]}-{text[4:6]}-{text[6:]}"
        return date.fromisoformat(text[:10])
