from dataclasses import dataclass
from datetime import date
import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from packages.core.entities import Bar

MAX_KLINE_LIMIT = 20000


@dataclass(frozen=True)
class TencentQuoteConfig:
    enabled: bool = False
    timeout: float = 2.0


class TencentQuoteProvider:
    base_url = "https://qt.gtimg.cn/q="
    kline_url = "https://web.ifzq.gtimg.cn/appstock/app/kline/kline"
    minute_kline_url = "https://ifzq.gtimg.cn/appstock/app/kline/mkline"

    def __init__(self, config: TencentQuoteConfig | None = None) -> None:
        self.config = config or TencentQuoteConfig()

    def get_quote(self, symbol: str) -> dict[str, object]:
        quotes = self.get_quotes([symbol])
        return quotes.get(_format_symbol(symbol), {})

    def get_bars(self, symbol: str, start: date | None = None, end: date | None = None) -> list[Bar]:
        return self.get_period_bars(symbol, "day", limit=2000, start=start, end=end)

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
        normalized_period = _kline_period(period)
        rows = self._kline_rows(symbol, normalized_period, limit=limit)
        bars = [
            Bar(
                symbol=_format_symbol(symbol),
                trade_date=date.fromisoformat(str(row[0])[:10]),
                open=float(row[1]),
                high=float(row[3]),
                low=float(row[4]),
                close=float(row[2]),
                volume=int(float(row[5])),
                amount=_optional_float(row[6]) if len(row) > 6 else None,
            )
            for row in rows
        ]
        if start:
            bars = [row for row in bars if row.trade_date >= start]
        if end:
            bars = [row for row in bars if row.trade_date <= end]
        return bars

    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        normalized_period = _minute_period(period)
        rows = self._minute_rows(symbol, normalized_period, limit)
        return [
            {
                "symbol": _format_symbol(symbol),
                "trade_date": _format_minute_time(str(row[0])),
                "open": float(row[1]),
                "high": float(row[3]),
                "low": float(row[4]),
                "close": float(row[2]),
                "volume": int(float(row[5])),
                "amount": _optional_float(row[7]) if len(row) > 7 else None,
                "source": "tencent",
            }
            for row in rows
        ]

    def get_quotes(self, symbols: list[str]) -> dict[str, dict[str, object]]:
        if not self.config.enabled or not symbols:
            return {}
        query = ",".join(_tencent_symbol(symbol) for symbol in symbols)
        payload = self._get_text(f"{self.base_url}{query}")
        output: dict[str, dict[str, object]] = {}
        for line in payload.split(";"):
            quote = _parse_quote(line)
            if quote:
                output[str(quote["symbol"])] = quote
        return output

    def _get_text(self, url: str) -> str:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"})
        with urlopen(request, timeout=self.config.timeout) as response:
            return response.read().decode("gbk", errors="ignore")

    def _get_json(self, url: str) -> dict[str, Any]:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"})
        with urlopen(request, timeout=self.config.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _kline_rows(self, symbol: str, period: str, limit: int) -> list[list[str]]:
        tencent_symbol = _tencent_symbol(symbol)
        safe_limit = min(max(limit, 1), MAX_KLINE_LIMIT)
        params = {"param": f"{tencent_symbol},{period},,,{safe_limit}"}
        payload = self._get_json(f"{self.kline_url}?{urlencode(params)}")
        data = payload.get("data")
        if not isinstance(data, dict):
            return []
        rows = data.get(tencent_symbol, {}).get(period, [])
        return rows if isinstance(rows, list) else []

    def _minute_rows(self, symbol: str, period: str, limit: int) -> list[list[str]]:
        tencent_symbol = _tencent_symbol(symbol)
        safe_limit = min(max(limit, 1), MAX_KLINE_LIMIT)
        params = {"param": f"{tencent_symbol},{period},,,{safe_limit}"}
        payload = self._get_json(f"{self.minute_kline_url}?{urlencode(params)}")
        data = payload.get("data")
        if not isinstance(data, dict):
            return []
        rows = data.get(tencent_symbol, {}).get(period, [])
        return rows[-safe_limit:] if isinstance(rows, list) else []


def _parse_quote(line: str) -> dict[str, object]:
    if "=\"" not in line:
        return {}
    key, raw = line.split("=\"", maxsplit=1)
    market_symbol = key.replace("v_", "").strip()
    values = raw.rstrip("\"").split("~")
    if len(values) < 33:
        return {}
    symbol = _normal_symbol(market_symbol)
    latest = _optional_float(values[3])
    previous = _optional_float(values[4])
    change_pct = _optional_float(values[32])
    if change_pct is not None:
        change_pct /= 100
    elif latest is not None and previous:
        change_pct = (latest - previous) / previous
    return {
        "symbol": symbol,
        "latest": latest,
        "change_pct": change_pct,
        "volume": _optional_int(values[6]),
        "source": "tencent",
        "latest_date": _format_quote_time(values[30] if len(values) > 30 else ""),
        "latest_time": _format_quote_timestamp(values[30] if len(values) > 30 else ""),
        "name": values[1] if len(values) > 1 else symbol,
        "open": _optional_float(values[5]),
        "high": _optional_float(values[33] if len(values) > 33 else None),
        "low": _optional_float(values[34] if len(values) > 34 else None),
        "amount": _optional_float(values[37] if len(values) > 37 else None),
    }


def _format_symbol(symbol: str) -> str:
    value = symbol.upper()
    if "." in value:
        return value
    if value.startswith(("4", "8", "92")):
        return f"{value}.BJ"
    if value.startswith(("6", "9")):
        return f"{value}.SH"
    return f"{value}.SZ"


def _tencent_symbol(symbol: str) -> str:
    code, market = _format_symbol(symbol).split(".", maxsplit=1)
    prefix = {"SH": "sh", "SZ": "sz", "BJ": "bj"}.get(market, "sz")
    return f"{prefix}{code}"


def _minute_period(period: str) -> str:
    value = period.lower().removeprefix("m")
    if value not in {"1", "5", "15", "30", "60"}:
        raise ValueError(f"unsupported tencent minute period: {period}")
    return f"m{value}"


def _kline_period(period: str) -> str:
    value = period.lower()
    if value not in {"day", "week", "month"}:
        raise ValueError(f"unsupported tencent kline period: {period}")
    return value


def _format_minute_time(value: str) -> str:
    if len(value) >= 12 and value[:12].isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:8]} {value[8:10]}:{value[10:12]}"
    return value


def _normal_symbol(value: str) -> str:
    text = value.upper()
    if text.startswith("SH"):
        return f"{text[2:]}.SH"
    if text.startswith("SZ"):
        return f"{text[2:]}.SZ"
    if text.startswith("BJ"):
        return f"{text[2:]}.BJ"
    return _format_symbol(text)


def _format_quote_time(value: str) -> str | None:
    if len(value) < 8 or not value[:8].isdigit():
        return None
    return f"{value[:4]}-{value[4:6]}-{value[6:8]}"


def _format_quote_timestamp(value: str) -> str | None:
    if len(value) >= 14 and value[:14].isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:8]} {value[8:10]}:{value[10:12]}:{value[12:14]}"
    if len(value) >= 12 and value[:12].isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:8]} {value[8:10]}:{value[10:12]}:00"
    return _format_quote_time(value)


def _optional_float(value: Any) -> float | None:
    if value in (None, "-", ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_int(value: Any) -> int | None:
    number = _optional_float(value)
    return int(number) if number is not None else None
