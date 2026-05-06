from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps/api"))

from app.core.config import settings
from packages.data.cache_warmer import warm_symbol_cache, warm_symbol_minute_cache
from packages.data.eastmoney_provider import EastmoneyConfig, EastmoneyProvider
from packages.data.hybrid_provider import HybridMarketDataConfig, HybridMarketDataProvider
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from strategy_optimizer.research_universe import RESEARCH_SYMBOLS_BY_THEME, research_symbols


def main() -> int:
    parser = argparse.ArgumentParser(description="Explicitly warm research-universe market cache for optimizer validation.")
    parser.add_argument("--provider", choices=["tencent", "eastmoney", "hybrid"], default="tencent")
    parser.add_argument("--allow-network", action="store_true", help="required because this script contacts quote providers")
    parser.add_argument("--themes", default="all", help=f"comma themes or all: {','.join(RESEARCH_SYMBOLS_BY_THEME)}")
    parser.add_argument("--periods", default="day,30m")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-symbols", type=int, default=0)
    parser.add_argument("--cache-dir", default=settings.market_data_cache_path)
    args = parser.parse_args()

    if not args.allow_network:
        print(json.dumps({"status": "blocked", "reason": "--allow-network required"}, ensure_ascii=False))
        return 2

    themes = None if args.themes == "all" else [item.strip() for item in args.themes.split(",") if item.strip()]
    symbols = research_symbols(themes)
    if args.max_symbols > 0:
        symbols = symbols[: args.max_symbols]
    periods = [item.strip() for item in args.periods.split(",") if item.strip()]
    provider = _provider(args.provider)

    results = []
    for symbol in symbols:
        for period in periods:
            try:
                if period == "day":
                    result = warm_symbol_cache(provider, symbol, args.cache_dir, limit=args.limit, period="day")
                else:
                    result = warm_symbol_minute_cache(provider, symbol, args.cache_dir, period=period, limit=args.limit)
                results.append({**result, "status": "ok"})
            except Exception as exc:
                results.append({"symbol": symbol, "period": period, "status": "failed", "rows": 0, "error": str(exc)[:240]})

    ok = [row for row in results if row.get("status") == "ok" and int(row.get("rows") or 0) > 0]
    print(json.dumps({
        "status": "ok",
        "provider": args.provider,
        "themes": args.themes,
        "symbols": len(symbols),
        "periods": periods,
        "success": len(ok),
        "results": results,
    }, ensure_ascii=False, indent=2))
    return 0


def _provider(name: str):
    if name == "eastmoney":
        return EastmoneyProvider(EastmoneyConfig(enabled=True, adjust=settings.eastmoney_adjust))
    if name == "hybrid":
        tencent = TencentQuoteProvider(TencentQuoteConfig(enabled=True))
        eastmoney = EastmoneyProvider(EastmoneyConfig(enabled=True, adjust=settings.eastmoney_adjust))
        return HybridMarketDataProvider(
            HybridMarketDataConfig(enabled=True),
            daily_providers=[tencent, eastmoney],
            minute_providers=[tencent, eastmoney],
            quote_provider=tencent,
        )
    return TencentQuoteProvider(TencentQuoteConfig(enabled=True))


if __name__ == "__main__":
    raise SystemExit(main())
