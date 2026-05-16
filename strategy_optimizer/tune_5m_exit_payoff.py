from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
from pathlib import Path

from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_multi_timeframe_early_pool import rank_multi_timeframe_early_pool
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _candidate_for_period, _local_cache_loader, _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Research-only sweep for 5m early-start exit/payoff parameters.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-trials", type=int, default=120)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    pool = rank_multi_timeframe_early_pool(args.market_cache_dir, top=args.top)
    symbols = [str(row["symbol"]) for row in pool]
    grid = _exit_param_grid()
    if args.max_trials > 0:
        grid = grid[: args.max_trials]
    rows = [_validate_combo(index, symbols, args.market_cache_dir, args.limit, params) for index, params in enumerate(grid, start=1)]
    rows.sort(key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["win_rate"]), float(row["closed_trades"])), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_5m_exit_payoff_sweep",
        "pool_size": len(symbols),
        "symbols": symbols,
        "trials": len(rows),
        "best": rows[0] if rows else None,
        "target_met": [row for row in rows if bool(row["target_met"])],
        "leaderboard": rows[:25],
    }
    output_path = args.output or args.artifacts_dir / "5m_exit_payoff_sweep.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "trials": len(rows),
        "pool_size": len(symbols),
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_win_rate": payload["best"]["win_rate"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "target_count": len(payload["target_met"]),
    }, ensure_ascii=False))


def _validate_combo(
    trial: int,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    params: dict[str, object],
) -> dict[str, object]:
    base = _candidate_for_period("5m", symbols)
    candidate = StrategyCandidate(
        id=f"multi_timeframe_early_5m_exit_{trial:04d}",
        description=f"5m early-start exit/payoff sweep trial={trial}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=base.symbols,
        params={**base.params, **params},
    )
    target = _target_for_period("5m")
    result = validate_candidate(candidate, _local_cache_loader(market_cache_dir, limit), None)
    summary = _summary(
        result,
        candidate.params,
        target_return=target.target_return,
        target_win_rate=target.target_win_rate,
        min_closed_trades=target.min_closed_trades,
        max_holding_days=target.max_holding_days,
    )
    return {
        **{key: value for key, value in summary.items() if key != "params"},
        "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
        "params": params,
    }


def _exit_param_grid() -> list[dict[str, object]]:
    return [
        {
            "target_pct": target,
            "stop_loss_pct": stop,
            "trailing_activation_pct": activation,
            "trailing_giveback_pct": giveback,
            "early_failure_bars": failure_bars,
            "early_failure_return_pct": failure_return,
            "max_hold_bars": max_hold,
        }
        for target, stop, activation, giveback, failure_bars, failure_return, max_hold in itertools.product(
            [0.012, 0.018, 0.024, 0.032],
            [0.006, 0.010, 0.014],
            [0.008, 0.014, 0.020],
            [0.004, 0.008, 0.012],
            [3, 5, 8],
            [-0.002, -0.005, -0.008],
            [12, 24, 36],
        )
    ]


if __name__ == "__main__":
    main()
