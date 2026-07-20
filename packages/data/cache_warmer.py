from datetime import date
import json
from pathlib import Path

from packages.core.entities import Bar
from typing import Protocol

from packages.data.base import MarketDataProvider


class MinuteMarketDataProvider(Protocol):
    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        ...


def warm_symbol_cache(
    provider: MarketDataProvider,
    symbol: str,
    cache_dir: str | Path,
    *,
    start: date | None = None,
    end: date | None = None,
    limit: int = 20000,
    period: str = "day",
) -> dict[str, object]:
    period_method = getattr(provider, "get_period_bars", None)
    if period in {"week", "month"} and callable(period_method):
        rows = period_method(symbol=symbol, period=period, limit=limit, start=start, end=end)
    else:
        rows = provider.get_bars(symbol=symbol, start=start, end=end)
    payload = [_serialize_bar(row) for row in rows][-limit:]
    path = Path(cache_dir) / cache_key(symbol, period)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return {
        "symbol": symbol,
        "period": period,
        "rows": len(payload),
        "start": payload[0]["trade_date"] if payload else None,
        "end": payload[-1]["trade_date"] if payload else None,
        "path": str(path),
    }


def warm_symbol_minute_cache(
    provider: MinuteMarketDataProvider,
    symbol: str,
    cache_dir: str | Path,
    *,
    period: str,
    limit: int = 20000,
) -> dict[str, object]:
    provider_period = period.lower().removesuffix("m")
    rows = provider.get_minute_bars(symbol=symbol, period=provider_period, limit=limit)
    incoming = [_serialize_minute_row(row) for row in rows]
    path = Path(cache_dir) / cache_key(symbol, period)
    existing = _read_rows(path)
    payload = _merge_rows(existing, incoming)[-limit:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return {
        "symbol": symbol,
        "period": period,
        "rows": len(payload),
        "added": max(0, len(payload) - len(existing)),
        "fetched": len(incoming),
        "start": payload[0]["trade_date"] if payload else None,
        "end": payload[-1]["trade_date"] if payload else None,
        "path": str(path),
    }


def cache_key(symbol: str, period: str) -> str:
    return f"{symbol.upper().replace('.', '_')}_{period}.json"


def _serialize_bar(row: Bar) -> dict[str, object]:
    return {
        "symbol": row.symbol,
        "trade_date": row.trade_date.isoformat(),
        "open": row.open,
        "high": row.high,
        "low": row.low,
        "close": row.close,
        "volume": row.volume,
        "amount": row.amount,
    }


def _serialize_minute_row(row: dict[str, object]) -> dict[str, object]:
    return {
        "symbol": str(row["symbol"]),
        "trade_date": str(row["trade_date"]),
        "open": float(row["open"]),
        "high": float(row["high"]),
        "low": float(row["low"]),
        "close": float(row["close"]),
        "volume": int(float(row.get("volume", 0))),
        "amount": float(row["amount"]) if row.get("amount") is not None else None,
    }


def _read_rows(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return rows if isinstance(rows, list) else []


def _merge_rows(existing: list[dict[str, object]], incoming: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = {str(row.get("trade_date")): row for row in existing if row.get("trade_date")}
    rows.update({str(row.get("trade_date")): row for row in incoming if row.get("trade_date")})
    return [rows[key] for key in sorted(rows)]
