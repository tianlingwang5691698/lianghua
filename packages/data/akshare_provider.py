from dataclasses import dataclass
from datetime import date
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
        start_date = start or date(1990, 1, 1)
        if self._is_index_symbol(symbol):
            return self._get_index_bars(akshare, symbol, start_date, end_date)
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
                amount=self._optional_float(row, "成交额"),
            )
            for _, row in frame.iterrows()
        ]

    def _get_index_bars(self, akshare: Any, symbol: str, start: date, end: date) -> list[Bar]:
        frame = akshare.stock_zh_index_daily_em(symbol=self._index_symbol(symbol))
        rows = []
        for _, row in frame.iterrows():
            trade_date = self._parse_date(row.get("date", row.get("日期")))
            if trade_date < start or trade_date > end:
                continue
            rows.append(
                Bar(
                    symbol=self._format_symbol(symbol),
                    trade_date=trade_date,
                    open=float(row.get("open", row.get("开盘"))),
                    high=float(row.get("high", row.get("最高"))),
                    low=float(row.get("low", row.get("最低"))),
                    close=float(row.get("close", row.get("收盘"))),
                    volume=int(float(row.get("volume", row.get("成交量", 0)))),
                    amount=self._optional_float(row, "amount", "成交额"),
                )
            )
        return rows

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
                "amount": self._optional_float(row, "成交额"),
            }
            for _, row in rows.iterrows()
        ]

    @staticmethod
    def _optional_float(row: Any, *keys: str) -> float | None:
        for key in keys:
            value = row.get(key)
            if value is not None and value != "":
                return float(value)
        return None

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
    def _is_index_symbol(symbol: str) -> bool:
        return symbol.upper() in {"000001.SH", "399001.SZ", "399006.SZ", "000300.SH", "000905.SH", "000852.SH"}

    @staticmethod
    def _index_symbol(symbol: str) -> str:
        code, market = symbol.upper().split(".", maxsplit=1)
        prefix = "sh" if market == "SH" else "sz"
        return f"{prefix}{code}"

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
