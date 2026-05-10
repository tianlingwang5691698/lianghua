from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _sample_symbols
from strategy_optimizer.optimize_60m_return import _summary
from strategy_optimizer.optimize_60m_return import _target_met
from strategy_optimizer.period_targets import period_target
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _load_candidate
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate one return candidate across multiple random samples.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--period", choices=["30m", "60m", "day"], default="30m")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--seeds", type=str, default="20260521,20260522,20260523")
    parser.add_argument("--random-symbols", type=int, default=16)
    parser.add_argument("--symbol-filter", choices=["all", "strong", "elite"], default="strong")
    parser.add_argument("--target-return", type=float, default=None)
    parser.add_argument("--target-win-rate", type=float, default=None)
    parser.add_argument("--min-closed-trades", type=float, default=None)
    parser.add_argument("--max-holding-days", type=float, default=None)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    target = period_target(args.period)
    target_return = args.target_return if args.target_return is not None else target.target_return
    target_win_rate = args.target_win_rate if args.target_win_rate is not None else target.target_win_rate
    min_closed_trades = args.min_closed_trades if args.min_closed_trades is not None else target.min_closed_trades
    max_holding_days = args.max_holding_days if args.max_holding_days is not None else target.max_holding_days

    candidate = _load_candidate(args.candidate)
    seeds = [int(item.strip()) for item in args.seeds.split(",") if item.strip()]
    runs = [
        _validate_seed(
            candidate,
            seed=seed,
            period=args.period,
            random_symbols=args.random_symbols,
            symbol_filter=args.symbol_filter,
            market_cache_dir=args.market_cache_dir,
            limit=args.limit,
            target_return=target_return,
            target_win_rate=target_win_rate,
            min_closed_trades=min_closed_trades,
            max_holding_days=max_holding_days,
        )
        for seed in seeds
    ]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_return_candidate_generalization",
        "candidate_id": candidate.id,
        "period": args.period,
        "random_symbols": args.random_symbols,
        "symbol_filter": args.symbol_filter,
        "target_return": target_return,
        "target_win_rate": target_win_rate,
        "min_closed_trades": min_closed_trades,
        "max_holding_days": max_holding_days,
        "run_count": len(runs),
        "target_pass_count": sum(1 for row in runs if bool(row["target_met"])),
        "target_pass_rate": round(sum(1 for row in runs if bool(row["target_met"])) / max(len(runs), 1), 4),
        "aggregate": _aggregate_runs(runs),
        "runs": runs,
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_return_candidate_generalization.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "candidate_id": candidate.id,
        "target_pass_rate": payload["target_pass_rate"],
        "aggregate_average_return": payload["aggregate"]["average_return"],
        "aggregate_win_rate": payload["aggregate"]["win_rate"],
        "worst_average_return": payload["aggregate"]["worst_average_return"],
    }, ensure_ascii=False))


def _validate_seed(
    candidate: StrategyCandidate,
    *,
    seed: int,
    period: str,
    random_symbols: int,
    symbol_filter: str,
    market_cache_dir: Path,
    limit: int,
    target_return: float,
    target_win_rate: float,
    min_closed_trades: float,
    max_holding_days: float,
) -> dict[str, object]:
    symbols = _sample_symbols(market_cache_dir, period, random_symbols, random.Random(seed), symbol_filter)
    sampled = StrategyCandidate(
        id=f"{candidate.id}_seed_{seed}",
        description=f"{candidate.description} / seed={seed}",
        strategy=candidate.strategy,
        playbook=candidate.playbook,
        periods=[period],
        symbols=symbols,
        params=candidate.params,
    )
    result = validate_candidate(sampled, _make_cached_bar_loader(symbols, period, limit), None)
    summary = _summary(
        result,
        candidate.params,
        target_return=target_return,
        target_win_rate=target_win_rate,
        min_closed_trades=min_closed_trades,
        max_holding_days=max_holding_days,
    )
    return {
        "seed": seed,
        "symbols": symbols,
        "target_met": _target_met(summary, target_return, min_closed_trades, target_win_rate, max_holding_days),
        "candidate_id": summary["candidate_id"],
        "average_return": summary["average_return"],
        "closed_trades": summary["closed_trades"],
        "win_rate": summary["win_rate"],
        "case_coverage": summary["case_coverage"],
        "max_drawdown": summary["max_drawdown"],
        "average_holding_days": summary["average_holding_days"],
        "active_case_count": summary["active_case_count"],
        "case_count": summary["case_count"],
    }


def _aggregate_runs(runs: list[dict[str, object]]) -> dict[str, object]:
    if not runs:
        return {
            "average_return": 0.0,
            "win_rate": 0.0,
            "closed_trades": 0.0,
            "case_coverage": 0.0,
            "max_drawdown": 0.0,
            "average_holding_days": 0.0,
            "worst_average_return": 0.0,
        }
    return {
        "average_return": _average(runs, "average_return"),
        "win_rate": _average(runs, "win_rate"),
        "closed_trades": _average(runs, "closed_trades"),
        "case_coverage": _average(runs, "case_coverage"),
        "max_drawdown": _average(runs, "max_drawdown"),
        "average_holding_days": _average(runs, "average_holding_days"),
        "worst_average_return": round(min(float(row.get("average_return") or 0) for row in runs), 4),
    }


def _average(rows: list[dict[str, object]], key: str) -> float:
    return round(sum(float(row.get(key) or 0) for row in rows) / max(len(rows), 1), 4)


if __name__ == "__main__":
    main()
