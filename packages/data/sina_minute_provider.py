from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class SinaMinuteConfig:
    enabled: bool = False
    timeout: float = 8.0


class SinaMinuteProvider:
    base_url = "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_data=/CN_MarketDataService.getKLineData"

    def __init__(self, config: SinaMinuteConfig | None = None) -> None:
        self.config = config or SinaMinuteConfig()

    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        params = {
            "symbol": _sina_symbol(symbol),
            "scale": _period_scale(period),
            "ma": "no",
            "datalen": str(min(max(limit, 1), 1023)),
        }
        request = Request(
            f"{self.base_url}?{urlencode(params)}",
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn/"},
        )
        with urlopen(request, timeout=self.config.timeout) as response:
            payload = response.read().decode("utf-8")
        return _parse_payload(payload, symbol)[-limit:]


def _parse_payload(payload: str, symbol: str) -> list[dict[str, object]]:
    start = payload.find("[")
    end = payload.rfind("]") + 1
    if start < 0 or end <= start:
        return []
    rows = json.loads(payload[start:end])
    return [
        {
            "symbol": _format_symbol(symbol),
            "trade_date": str(row["day"]),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": int(float(row["volume"])),
            "amount": float(row["amount"]) if row.get("amount") not in (None, "") else None,
            "source": "sina",
        }
        for row in rows
    ]


def _period_scale(period: str) -> str:
    value = period.lower().removeprefix("m")
    if value not in {"1", "5", "15", "30", "60"}:
        raise ValueError(f"unsupported sina minute period: {period}")
    return value


def _sina_symbol(symbol: str) -> str:
    code, market = _format_symbol(symbol).split(".", maxsplit=1)
    prefix = {"SH": "sh", "SZ": "sz", "BJ": "bj"}.get(market, "sz")
    return f"{prefix}{code}"


def _format_symbol(symbol: str) -> str:
    value = symbol.upper()
    if "." in value:
        return value
    if value.startswith(("4", "8", "92")):
        return f"{value}.BJ"
    return f"{value}.SH" if value.startswith(("6", "9")) else f"{value}.SZ"
