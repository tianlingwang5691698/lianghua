from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps/api"))

from app.api.data import DEFAULT_A_SHARE_SYMBOLS, MARKET_MONITOR_GROUPS
from app.core.config import settings
from packages.data.akshare_provider import AkShareConfig, AkShareProvider
from packages.data.cache_warmer import warm_symbol_cache, warm_symbol_minute_cache
from packages.data.csv_provider import CsvMarketDataProvider
from packages.data.eastmoney_provider import EastmoneyConfig, EastmoneyProvider
from packages.data.hybrid_provider import HybridMarketDataConfig, HybridMarketDataProvider
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from packages.data.tushare_provider import TushareConfig, TushareProvider


def main() -> int:
    parser = argparse.ArgumentParser(description="Warm local market cache for dashboard quotes and K lines.")
    parser.add_argument("--provider", choices=["csv", "akshare", "eastmoney", "tencent", "hybrid", "tushare"], default="csv")
    parser.add_argument("--allow-network", action="store_true", help="required for network providers")
    parser.add_argument("--symbols", default="", help="comma separated symbols; default uses market monitor symbols")
    parser.add_argument("--cache-dir", default=settings.market_data_cache_path)
    parser.add_argument("--data-dir", default=settings.market_data_path)
    parser.add_argument("--limit", type=int, default=5000)
    parser.add_argument("--period", choices=["day", "1m", "5m", "15m", "30m", "60m"], default="day")
    parser.add_argument("--start", default="")
    parser.add_argument("--end", default="")
    args = parser.parse_args()

    if args.provider != "csv" and not args.allow_network:
        print(json.dumps({"status": "blocked", "reason": "--allow-network required"}, ensure_ascii=False))
        return 2
    if args.period != "day" and args.provider == "csv":
        print(json.dumps({"status": "blocked", "reason": "minute periods require a minute-capable network provider"}, ensure_ascii=False))
        return 2

    provider = _provider(args.provider, args.data_dir)
    symbols = _symbols(args.symbols)
    results = []
    for symbol in symbols:
        try:
            if args.period == "day":
                results.append(
                    warm_symbol_cache(
                        provider,
                        symbol,
                        args.cache_dir,
                        start=_parse_date(args.start),
                        end=_parse_date(args.end),
                        limit=args.limit,
                    )
                )
            else:
                results.append(warm_symbol_minute_cache(provider, symbol, args.cache_dir, period=args.period, limit=args.limit))
        except Exception as exc:
            results.append({"symbol": symbol, "period": args.period, "rows": 0, "error": str(exc)})

    print(json.dumps({"status": "ok", "provider": args.provider, "count": len(results), "results": results}, ensure_ascii=False, indent=2))
    return 0


def _provider(name: str, data_dir: str):
    if name == "akshare":
        return AkShareProvider(AkShareConfig(enabled=True, adjust=settings.akshare_adjust))
    if name == "eastmoney":
        return EastmoneyProvider(EastmoneyConfig(enabled=True, adjust=settings.eastmoney_adjust))
    if name == "tencent":
        return TencentQuoteProvider(TencentQuoteConfig(enabled=True))
    if name == "hybrid":
        tencent = TencentQuoteProvider(TencentQuoteConfig(enabled=True))
        eastmoney = EastmoneyProvider(EastmoneyConfig(enabled=True, adjust=settings.eastmoney_adjust))
        akshare = AkShareProvider(AkShareConfig(enabled=True, adjust=settings.akshare_adjust))
        return HybridMarketDataProvider(
            HybridMarketDataConfig(enabled=True),
            daily_providers=[tencent, akshare, eastmoney],
            minute_providers=[tencent, eastmoney, akshare],
            quote_provider=tencent,
        )
    if name == "tushare":
        return TushareProvider(TushareConfig(token=settings.tushare_token, enabled=True))
    return CsvMarketDataProvider(data_dir)


def _symbols(value: str) -> list[str]:
    if value.strip():
        return [item.strip().upper() for item in value.split(",") if item.strip()]
    rows = list(DEFAULT_A_SHARE_SYMBOLS)
    for group in MARKET_MONITOR_GROUPS:
        rows.extend(group["symbols"])
    return list(dict.fromkeys(rows))


def _parse_date(value: str) -> date | None:
    return date.fromisoformat(value) if value else None


if __name__ == "__main__":
    raise SystemExit(main())
