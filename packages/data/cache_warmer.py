from datetime import date
import json
from pathlib import Path

from packages.core.entities import Bar
from packages.data.base import MarketDataProvider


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
