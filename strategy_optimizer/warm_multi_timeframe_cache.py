from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Protocol

from packages.data.cache_warmer import warm_symbol_minute_cache
from packages.data.eastmoney_provider import EastmoneyConfig, EastmoneyProvider
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR


class MinuteProvider(Protocol):
    def get_minute_bars(self, symbol: str, period: str, limit: int = 120) -> list[dict[str, object]]:
        ...


def main() -> None:
    parser = argparse.ArgumentParser(description="Check or explicitly warm 5m/15m cache for multi-timeframe research.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--periods", nargs="+", default=["5m", "15m"])
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--provider", choices=["tencent", "eastmoney"], default="tencent")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-symbols", type=int, default=0)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    symbols = research_symbols(args.themes)
    if args.max_symbols > 0:
        symbols = symbols[: args.max_symbols]
    periods = [period.lower() for period in args.periods]
    before = cache_coverage(args.market_cache_dir, symbols, periods)
    warmed: list[dict[str, object]] = []
    if args.allow_network:
        provider = _provider(args.provider)
        for symbol in symbols:
            for period in periods:
                if _cached_rows(args.market_cache_dir, symbol, period) <= 0:
                    warmed.append(warm_symbol_minute_cache(provider, symbol, args.market_cache_dir, period=period, limit=args.limit))
    after = cache_coverage(args.market_cache_dir, symbols, periods)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_multi_timeframe_cache_warm",
        "provider": args.provider,
        "allow_network": args.allow_network,
        "symbols": symbols,
        "periods": periods,
        "before": before,
        "warmed": warmed,
        "after": after,
    }
    output_path = args.output or args.artifacts_dir / "multi_timeframe_cache_status.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "output": str(output_path), "allow_network": args.allow_network, "before": before, "after": after}, ensure_ascii=False))


def cache_coverage(cache_dir: Path, symbols: list[str], periods: list[str]) -> dict[str, object]:
    rows = []
    for period in periods:
        ready = [symbol for symbol in symbols if _cached_rows(cache_dir, symbol, period) > 0]
        missing = [symbol for symbol in symbols if symbol not in ready]
        rows.append({
            "period": period,
            "total": len(symbols),
            "ready": len(ready),
            "missing": len(missing),
            "missing_symbols": missing[:30],
        })
    return {
        "total_symbols": len(symbols),
        "periods": rows,
        "all_periods_ready": sum(1 for symbol in symbols if all(_cached_rows(cache_dir, symbol, period) > 0 for period in periods)),
    }


def _cached_rows(cache_dir: Path, symbol: str, period: str) -> int:
    path = cache_dir / f"{symbol.upper().replace('.', '_')}_{period}.json"
    if not path.exists():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    return len(payload) if isinstance(payload, list) else 0


def _provider(name: str) -> MinuteProvider:
    if name == "eastmoney":
        return EastmoneyProvider(EastmoneyConfig(enabled=True))
    return TencentQuoteProvider(TencentQuoteConfig(enabled=True, timeout=5.0))


if __name__ == "__main__":
    main()
