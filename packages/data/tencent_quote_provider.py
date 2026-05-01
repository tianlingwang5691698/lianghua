from dataclasses import dataclass
from typing import Any
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class TencentQuoteConfig:
    enabled: bool = False
    timeout: float = 2.0


class TencentQuoteProvider:
    base_url = "https://qt.gtimg.cn/q="

    def __init__(self, config: TencentQuoteConfig | None = None) -> None:
        self.config = config or TencentQuoteConfig()

    def get_quote(self, symbol: str) -> dict[str, object]:
        quotes = self.get_quotes([symbol])
        return quotes.get(_format_symbol(symbol), {})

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
    if value.startswith(("6", "9")):
        return f"{value}.SH"
    return f"{value}.SZ"


def _tencent_symbol(symbol: str) -> str:
    code, market = _format_symbol(symbol).split(".", maxsplit=1)
    return f"{'sh' if market == 'SH' else 'sz'}{code}"


def _normal_symbol(value: str) -> str:
    text = value.upper()
    if text.startswith("SH"):
        return f"{text[2:]}.SH"
    if text.startswith("SZ"):
        return f"{text[2:]}.SZ"
    return _format_symbol(text)


def _format_quote_time(value: str) -> str | None:
    if len(value) < 8 or not value[:8].isdigit():
        return None
    return f"{value[:4]}-{value[4:6]}-{value[6:8]}"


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
