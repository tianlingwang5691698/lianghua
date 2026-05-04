from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from app.api.data import bars as market_bars

from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate


OPTIMIZER_ROOT = Path(__file__).resolve().parent
DEFAULT_CANDIDATES_DIR = OPTIMIZER_ROOT / "candidates"
DEFAULT_ARTIFACTS_DIR = OPTIMIZER_ROOT / "artifacts"
DEFAULT_MARKET_CACHE_DIR = Path("data/cache/market")


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank research-only strategy candidates.")
    parser.add_argument("--candidates-dir", type=Path, default=DEFAULT_CANDIDATES_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--random-symbols", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20260504)
    args = parser.parse_args()

    candidates = [_load_candidate(path) for path in sorted(args.candidates_dir.glob("*.json"))]
    rng = random.Random(args.seed)
    candidates = [
        _with_random_symbols(candidate, args.market_cache_dir, args.random_symbols, rng)
        for candidate in candidates
    ]

    def load_bars(symbol: str, period: str) -> list[dict[str, Any]]:
        return market_bars(symbol=symbol, period=period, limit=args.limit)

    leaderboard = [validate_candidate(candidate, load_bars) for candidate in candidates]
    leaderboard.sort(key=lambda row: float(row["average_score"]), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only",
        "seed": args.seed,
        "random_symbols": args.random_symbols,
        "ranking_rule": "return + profit_factor + win_rate - drawdown - holding_mismatch - sample_penalty",
        "leaderboard": leaderboard,
    }
    output_path = args.artifacts_dir / "leaderboard.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "leaderboard_file": str(output_path), "candidates": len(leaderboard)}, ensure_ascii=False))


def _load_candidate(path: Path) -> StrategyCandidate:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return StrategyCandidate(
        id=str(payload.get("id") or path.stem),
        description=str(payload.get("description") or path.stem),
        strategy=str(payload["strategy"]),
        playbook=str(payload.get("playbook") or payload["strategy"]),
        periods=[str(item) for item in payload.get("periods", [])],
        symbols=[str(item).upper() for item in payload.get("symbols", [])],
        params=dict(payload.get("params", {})),
    )


def _with_random_symbols(
    candidate: StrategyCandidate,
    market_cache_dir: Path,
    random_symbols: int,
    rng: random.Random,
) -> StrategyCandidate:
    if random_symbols <= 0:
        return candidate
    pool = _symbols_with_periods(market_cache_dir, candidate.periods)
    if not pool:
        return candidate
    sample_size = min(random_symbols, len(pool))
    symbols = sorted(rng.sample(pool, sample_size))
    return StrategyCandidate(
        id=candidate.id,
        description=f"{candidate.description} / random_sample={sample_size}",
        strategy=candidate.strategy,
        playbook=candidate.playbook,
        periods=candidate.periods,
        symbols=symbols,
        params=candidate.params,
    )


def _symbols_with_periods(market_cache_dir: Path, periods: list[str]) -> list[str]:
    period_sets = [_cached_symbols_for_period(market_cache_dir, period) for period in periods]
    if not period_sets:
        return []
    common = set.intersection(*period_sets)
    return sorted(symbol for symbol in common if not symbol.startswith(("000001.SH", "399001.SZ", "399006.SZ")))


def _cached_symbols_for_period(market_cache_dir: Path, period: str) -> set[str]:
    symbols: set[str] = set()
    suffix = f"_{period}.json"
    for path in market_cache_dir.glob(f"*{suffix}"):
        symbol = _symbol_from_cache_name(path.name, suffix)
        if symbol:
            symbols.add(symbol)
    return symbols


def _symbol_from_cache_name(name: str, suffix: str) -> str:
    stem = name.removesuffix(suffix)
    parts = stem.rsplit("_", 1)
    if len(parts) != 2:
        return ""
    code, market = parts
    return f"{code}.{market}".upper()


if __name__ == "__main__":
    main()
