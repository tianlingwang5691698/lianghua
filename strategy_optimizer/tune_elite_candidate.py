from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from strategy_optimizer.optimize_60m_return import _candidate_file_payload
from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _summary
from strategy_optimizer.optimize_60m_return import _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _load_candidate
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate
from strategy_optimizer.sweep_elite_pool import ranked_strength_symbols


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune an existing elite-pool return candidate against a fixed pool width.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--period", choices=["30m", "60m"], default="30m")
    parser.add_argument("--width", type=int, default=10)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--trials", type=int, default=800)
    parser.add_argument("--seed", type=int, default=20260511)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--target-return", type=float, default=0.05)
    parser.add_argument("--target-win-rate", type=float, default=0.55)
    parser.add_argument("--min-closed-trades", type=float, default=4.0)
    parser.add_argument("--max-holding-days", type=float, default=5.0)
    parser.add_argument("--stop-after-targets", type=int, default=0)
    parser.add_argument("--write-best", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    base = _load_candidate(args.candidate)
    ranked = ranked_strength_symbols(args.market_cache_dir, args.period)
    symbols = [str(row["symbol"]) for row in ranked[:args.width]]
    load_bars = _make_cached_bar_loader(symbols, args.period, args.limit)
    rng = random.Random(args.seed)
    leaderboard: list[dict[str, object]] = []
    target_hit_count = 0

    base_summary = _validate_variant(
        base,
        candidate_id=f"{base.id}_base_top_{args.width}",
        symbols=symbols,
        period=args.period,
        params=base.params,
        load_bars=load_bars,
        target_return=args.target_return,
        target_win_rate=args.target_win_rate,
        min_closed_trades=args.min_closed_trades,
        max_holding_days=args.max_holding_days,
    )
    leaderboard.append(base_summary)

    for trial in range(args.trials):
        params = _mutate_params(base.params, rng)
        summary = _validate_variant(
            base,
            candidate_id=f"{base.id}_tuned_top_{args.width}_{trial:04d}",
            symbols=symbols,
            period=args.period,
            params=params,
            load_bars=load_bars,
            target_return=args.target_return,
            target_win_rate=args.target_win_rate,
            min_closed_trades=args.min_closed_trades,
            max_holding_days=args.max_holding_days,
        )
        leaderboard.append(summary)
        if _target_met(summary, args.target_return, args.min_closed_trades, args.target_win_rate, args.max_holding_days):
            target_hit_count += 1
            if args.stop_after_targets > 0 and target_hit_count >= args.stop_after_targets:
                break

    leaderboard.sort(key=lambda row: float(row["objective_score"]), reverse=True)
    target_leaders = [
        row for row in leaderboard
        if _target_met(row, args.target_return, args.min_closed_trades, args.target_win_rate, args.max_holding_days)
    ]
    write_row = target_leaders[0] if target_leaders else leaderboard[0]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_elite_candidate_local_tune",
        "base_candidate_id": base.id,
        "period": args.period,
        "width": args.width,
        "seed": args.seed,
        "trials": len(leaderboard) - 1,
        "trials_requested": args.trials,
        "symbols": symbols,
        "target_return": args.target_return,
        "target_win_rate": args.target_win_rate,
        "min_closed_trades": args.min_closed_trades,
        "max_holding_days": args.max_holding_days,
        "base": base_summary,
        "best": leaderboard[0],
        "target_met": bool(target_leaders),
        "target_hit_count": len(target_leaders),
        "target_best": target_leaders[0] if target_leaders else None,
        "target_leaders": target_leaders[:10],
        "leaderboard": leaderboard[:50],
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_elite_top_{args.width}_tune.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_best:
        args.write_best.parent.mkdir(parents=True, exist_ok=True)
        args.write_best.write_text(
            json.dumps(_candidate_file_payload(write_row, args.write_best.stem), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "width": args.width,
        "base_average_return": base_summary["average_return"],
        "best_candidate": leaderboard[0]["candidate_id"],
        "best_average_return": leaderboard[0]["average_return"],
        "best_closed_trades": leaderboard[0]["closed_trades"],
        "best_win_rate": leaderboard[0]["win_rate"],
        "target_met": bool(target_leaders),
        "target_candidate": target_leaders[0]["candidate_id"] if target_leaders else None,
        "target_average_return": target_leaders[0]["average_return"] if target_leaders else None,
        "target_hit_count": len(target_leaders),
    }, ensure_ascii=False))


def _validate_variant(
    base: StrategyCandidate,
    *,
    candidate_id: str,
    symbols: list[str],
    period: str,
    params: dict[str, Any],
    load_bars: Any,
    target_return: float,
    target_win_rate: float,
    min_closed_trades: float,
    max_holding_days: float,
) -> dict[str, object]:
    candidate = StrategyCandidate(
        id=candidate_id,
        description=f"{base.description} / tuned elite top {len(symbols)}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=[period],
        symbols=symbols,
        params=params,
    )
    result = validate_candidate(candidate, load_bars, None)
    return _summary(
        result,
        params,
        target_return=target_return,
        target_win_rate=target_win_rate,
        min_closed_trades=min_closed_trades,
        max_holding_days=max_holding_days,
    )


def _mutate_params(base: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    params = dict(base)
    spaces: dict[str, list[Any]] = {
        "breakout_lookback": [10, 12, 14, 16, 20],
        "min_volume_ratio": [1.0, 1.05, 1.08, 1.12, 1.15, 1.25],
        "target_pct": [0.065, 0.075, 0.08, 0.09, 0.1, 0.12],
        "stop_loss_pct": [0.024, 0.03, 0.035, 0.04, 0.045],
        "trailing_activation_pct": [0.04, 0.05, 0.06, 0.07, 0.08],
        "trailing_giveback_pct": [0.018, 0.022, 0.026, 0.032, 0.04],
        "breakeven_activation_pct": [0.0, 0.018, 0.024, 0.035],
        "breakeven_floor_pct": [0.0, 0.006, 0.012, 0.018],
        "momentum_exit_min_return_pct": [0.0, 0.012, 0.018, 0.024],
        "max_hold_bars": [24, 28, 32, 36, 40],
        "pullback_lookback": [0, 3, 5, 8],
        "pullback_ma_pct": [0.014, 0.024, 0.04, 0.055],
        "momentum_lookback": [0, 3, 5, 8],
        "min_momentum_pct": [0.0, 0.006, 0.012, 0.018],
        "max_momentum_pct": [0.18, 0.28, 0.4, 0.55],
        "min_macd_hist_pct": [-0.004, -0.002, 0.0, 0.001],
        "consolidation_bars": [3, 4, 5, 6, 8],
        "max_consolidation_range_pct": [0.08, 0.11, 0.14, 0.18, 0.26],
        "min_close_position": [0.52, 0.56, 0.6, 0.64],
        "max_upper_shadow_pct": [0.024, 0.034, 0.045],
        "max_chase_pct": [0.035, 0.045, 0.055, 0.065],
        "min_reclaim_pct": [-0.001, 0.0, 0.003],
        "slope_bars": [2, 3, 4],
        "min_ma13_slope": [-0.001, 0.0, 0.001],
        "min_ma34_slope": [-0.002, 0.0, 0.001],
        "retest_lookback": [0, 3, 5, 8],
        "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
    }
    for key, values in spaces.items():
        if rng.random() < 0.82:
            params[key] = rng.choice(values)
    params["intrabar_target_enabled"] = True
    params["allow_soft_trend"] = True
    params["exit_mode"] = rng.choice(["managed", "target_stop_time"])
    if rng.random() < 0.35:
        params["entry_filters"] = rng.choice([
            {},
            {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.055},
            {"min_trend_strength": 0.012, "min_volume_ratio": 1.0, "max_chase_pct": 0.05},
            {"min_trend_strength": 0.018, "min_volume_ratio": 1.08, "max_chase_pct": 0.045},
        ])
    return params


if __name__ == "__main__":
    main()
