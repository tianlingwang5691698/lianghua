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
    parser = argparse.ArgumentParser(description="Research-only 60m tuning on positive multi-timeframe early-pool rows.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--max-symbols", type=int, default=6)
    parser.add_argument("--max-trials", type=int, default=96)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    pool = rank_multi_timeframe_early_pool(args.market_cache_dir, top=args.top)
    symbols = [str(row["symbol"]) for row in pool]
    baseline = validate_candidate(_candidate_for_period("60m", symbols), _local_cache_loader(args.market_cache_dir, args.limit), None)
    focus_symbols = _positive_60m_symbols(baseline, max_symbols=args.max_symbols)
    grid = _param_grid()
    if args.max_trials > 0:
        grid = grid[: args.max_trials]
    rows = [_validate_combo(index, focus_symbols, args.market_cache_dir, args.limit, params) for index, params in enumerate(grid, start=1)]
    rows.sort(key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["win_rate"]), float(row["closed_trades"])), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_multitimeframe_pool_tuning",
        "pool_size": len(symbols),
        "focus_symbols": focus_symbols,
        "baseline_positive_cases": _case_summary([case for case in baseline["cases"] if float(case.get("average_return") or 0) > 0]),
        "trials": len(rows),
        "best": rows[0] if rows else None,
        "target_met": [row for row in rows if bool(row["target_met"])],
        "leaderboard": rows[:25],
    }
    output_path = args.output or args.artifacts_dir / "60m_multitimeframe_pool_tuning.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "focus_symbols": focus_symbols,
        "trials": len(rows),
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_win_rate": payload["best"]["win_rate"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "target_count": len(payload["target_met"]),
    }, ensure_ascii=False))


def _positive_60m_symbols(result: dict[str, object], *, max_symbols: int) -> list[str]:
    cases = [case for case in result.get("cases", []) if isinstance(case, dict)]
    rows = [
        case for case in cases
        if float(case.get("average_return") or 0) > 0 and float(case.get("closed_trades") or 0) > 0
    ]
    rows.sort(key=lambda row: (float(row.get("average_return") or 0), float(row.get("win_rate") or 0), float(row.get("closed_trades") or 0)), reverse=True)
    return [str(row["symbol"]) for row in rows[:max(max_symbols, 0)]]


def _validate_combo(
    trial: int,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    params: dict[str, object],
) -> dict[str, object]:
    base = _candidate_for_period("60m", symbols)
    candidate = StrategyCandidate(
        id=f"multi_timeframe_60m_tune_{trial:04d}",
        description=f"60m multi-timeframe focused sweep trial={trial}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=base.symbols,
        params={**base.params, **params},
    )
    target = _target_for_period("60m")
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


def _param_grid() -> list[dict[str, object]]:
    return [
        {
            "breakout_lookback": breakout,
            "compression_lookback": compression,
            "max_compression_pct": max_compression,
            "min_volume_ratio": volume,
            "target_pct": target,
            "stop_loss_pct": stop,
            "trailing_activation_pct": trailing,
            "trailing_giveback_pct": giveback,
            "early_failure_bars": failure_bars,
            "max_hold_bars": max_hold,
        }
        for breakout, compression, max_compression, volume, target, stop, trailing, giveback, failure_bars, max_hold in itertools.product(
            [8, 12, 16],
            [4, 6, 8],
            [0.12, 0.16],
            [0.75, 0.9],
            [0.05, 0.065, 0.08],
            [0.012, 0.018],
            [0.035, 0.05],
            [0.012, 0.018],
            [2, 3],
            [8, 10, 12],
        )
    ]


def _case_summary(cases: list[dict[str, object]]) -> list[dict[str, object]]:
    return [
        {
            "symbol": str(case.get("symbol")),
            "average_return": case.get("average_return"),
            "win_rate": case.get("win_rate"),
            "closed_trades": case.get("closed_trades"),
        }
        for case in cases
    ]


if __name__ == "__main__":
    main()
