from dataclasses import dataclass
from datetime import date
import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


@dataclass(frozen=True)
class EastmoneyConfig:
    enabled: bool = False
    adjust: str = ""
    timeout: float = 8.0


class EastmoneyProvider(MarketDataProvider):
    base_url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"

    def __init__(self, config: EastmoneyConfig | None = None) -> None:
        self.config = config or EastmoneyConfig()

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        if not self.config.enabled:
            return []
        rows = self._request_klines(symbol, klt="101", start=start, end=end)
        return [
            Bar(
                symbol=self._format_symbol(symbol),
                trade_date=self._parse_date(row[0]),
                open=float(row[1]),
                high=float(row[3]),
                low=float(row[4]),
                close=float(row[2]),
                volume=int(float(row[5])),
                amount=float(row[6]) if row[6] else None,
            )
            for row in rows
        ]

    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        rows = self._request_klines(symbol, klt=period)[-limit:]
        return [
            {
                "symbol": self._format_symbol(symbol),
                "trade_date": row[0],
                "open": float(row[1]),
                "high": float(row[3]),
                "low": float(row[4]),
                "close": float(row[2]),
                "volume": int(float(row[5])),
                "amount": float(row[6]) if row[6] else None,
            }
            for row in rows
        ]

    def diagnostics(self, symbol: str = "000001.SZ") -> dict[str, object]:
        if not self.config.enabled:
            return {"status": "disabled", "message": "eastmoney disabled"}
        try:
            rows = self._request_klines(symbol, klt="101", limit=1)
        except Exception as exc:
            return {"status": "failed", "error_type": exc.__class__.__name__, "message": str(exc)[:240]}
        return {"status": "ok", "rows": len(rows), "latest": rows[-1][0] if rows else None}

    def _request_klines(
        self,
        symbol: str,
        *,
        klt: str,
        start: date | None = None,
        end: date | None = None,
        limit: int | None = None,
    ) -> list[list[str]]:
        params = {
            "secid": self._secid(symbol),
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            "klt": klt,
            "fqt": self._fqt(),
            "beg": self._format_date(start) if start else "19900101",
            "end": self._format_date(end) if end else "20500101",
        }
        if limit is not None:
            params["lmt"] = str(limit)
        payload = self._get_json(f"{self.base_url}?{urlencode(params)}")
        klines = ((payload.get("data") or {}).get("klines") or [])
        return [str(row).split(",") for row in klines]

    def _get_json(self, url: str) -> dict[str, Any]:
        request = Request(url, headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json,text/plain,*/*",
            "Referer": "https://quote.eastmoney.com/",
        })
        with urlopen(request, timeout=self.config.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _fqt(self) -> str:
        if self.config.adjust == "qfq":
            return "1"
        if self.config.adjust == "hfq":
            return "2"
        return "0"

    @staticmethod
    def _secid(symbol: str) -> str:
        code, market = EastmoneyProvider._format_symbol(symbol).split(".", maxsplit=1)
        return f"{'1' if market == 'SH' else '0'}.{code}"

    @staticmethod
    def _format_symbol(symbol: str) -> str:
        value = symbol.upper()
        if "." in value:
            return value
        if value.startswith(("6", "9")):
            return f"{value}.SH"
        return f"{value}.SZ"

    @staticmethod
    def _format_date(value: date) -> str:
        return value.strftime("%Y%m%d")

    @staticmethod
    def _parse_date(value: str) -> date:
        return date.fromisoformat(value[:10])
