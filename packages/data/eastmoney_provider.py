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
    quote_url = "https://push2.eastmoney.com/api/qt/stock/get"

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

    def get_quote(self, symbol: str) -> dict[str, object]:
        if not self.config.enabled:
            return {}
        params = {
            "secid": self._secid(symbol),
            "fields": "f43,f44,f45,f46,f47,f48,f57,f58,f60,f170",
        }
        data = (self._get_json(f"{self.quote_url}?{urlencode(params)}").get("data") or {})
        latest = self._scaled_price(data.get("f43"))
        previous = self._scaled_price(data.get("f60"))
        change_pct = self._scaled_pct(data.get("f170"))
        if change_pct is None and latest is not None and previous:
            change_pct = (latest - previous) / previous
        return {
            "latest": latest,
            "change_pct": change_pct,
            "volume": self._optional_int(data.get("f47")),
            "source": "eastmoney",
            "latest_date": None,
            "name": data.get("f58"),
            "open": self._scaled_price(data.get("f46")),
            "high": self._scaled_price(data.get("f44")),
            "low": self._scaled_price(data.get("f45")),
            "amount": self._optional_float(data.get("f48")),
        }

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

    @staticmethod
    def _scaled_price(value: Any) -> float | None:
        if value in (None, "-", ""):
            return None
        return float(value) / 100

    @staticmethod
    def _scaled_pct(value: Any) -> float | None:
        if value in (None, "-", ""):
            return None
        return float(value) / 10000

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        if value in (None, "-", ""):
            return None
        return int(float(value))

    @staticmethod
    def _optional_float(value: Any) -> float | None:
        if value in (None, "-", ""):
            return None
        return float(value)
