from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader, _summary, _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR, _load_candidate
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.sweep_elite_pool import ranked_strength_symbols


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune swing_pullback_60m against a fixed ranked pool.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--width", type=int, default=12)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--trials", type=int, default=1200)
    parser.add_argument("--seed", type=int, default=20260522)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--target-return", type=float, default=0.065)
    parser.add_argument("--target-win-rate", type=float, default=0.58)
    parser.add_argument("--min-closed-trades", type=float, default=2.0)
    parser.add_argument("--max-holding-days", type=float, default=6.0)
    parser.add_argument("--stop-after-targets", type=int, default=0)
    parser.add_argument("--write-best", type=Path, default=None)
    parser.add_argument("--profile", choices=["balanced", "high-return-exit", "sample-return-exit"], default="balanced")
    args = parser.parse_args()

    base = _load_candidate(args.candidate)
    ranked = ranked_strength_symbols(args.market_cache_dir, "60m")
    symbols = [str(row["symbol"]) for row in ranked[:args.width]]
    load_bars = _make_cached_bar_loader(symbols, "60m", args.limit)
    rng = random.Random(args.seed)
    leaderboard: list[dict[str, object]] = []
    target_hit_count = 0

    for trial in range(args.trials):
        params = _mutate(base.params, rng, args.profile)
        candidate = StrategyCandidate(
            id=f"swing_pullback_60m_tuned_top_{args.width}_{trial:04d}",
            description=f"60m swing pullback tuned top {args.width} trial {trial}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=["60m"],
            symbols=symbols,
            params=params,
        )
        result = validate_candidate(candidate, load_bars, None)
        summary = _summary(
            result,
            params,
            target_return=args.target_return,
            target_win_rate=args.target_win_rate,
            min_closed_trades=args.min_closed_trades,
            max_holding_days=args.max_holding_days,
        )
        leaderboard.append(summary)
        if _target_met(summary, args.target_return, args.min_closed_trades, args.target_win_rate, args.max_holding_days):
            target_hit_count += 1
            if args.stop_after_targets and target_hit_count >= args.stop_after_targets:
                break

    leaderboard.sort(key=lambda row: float(row["objective_score"]), reverse=True)
    target_leaders = [row for row in leaderboard if _target_met(row, args.target_return, args.min_closed_trades, args.target_win_rate, args.max_holding_days)]
    write_row = target_leaders[0] if target_leaders else leaderboard[0]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_swing_pullback_tune",
        "base_candidate_id": base.id,
        "width": args.width,
        "seed": args.seed,
        "trials": len(leaderboard),
        "symbols": symbols,
        "target_return": args.target_return,
        "target_win_rate": args.target_win_rate,
        "min_closed_trades": args.min_closed_trades,
        "max_holding_days": args.max_holding_days,
        "best": leaderboard[0] if leaderboard else None,
        "target_met": bool(target_leaders),
        "target_hit_count": len(target_leaders),
        "profile": args.profile,
        "target_best": target_leaders[0] if target_leaders else None,
        "leaderboard": leaderboard[:50],
    }
    output_path = args.artifacts_dir / f"60m_swing_pullback_top_{args.width}_tune.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_best:
        args.write_best.parent.mkdir(parents=True, exist_ok=True)
        args.write_best.write_text(json.dumps({
            "id": args.write_best.stem,
            "description": f"60m swing pullback tuned candidate from {write_row['candidate_id']}",
            "strategy": "swing_pullback_60m",
            "playbook": "intraday_quick",
            "periods": ["60m"],
            "symbols": [],
            "params": write_row["params"],
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "best_candidate": leaderboard[0]["candidate_id"] if leaderboard else None,
        "best_average_return": leaderboard[0]["average_return"] if leaderboard else None,
        "best_win_rate": leaderboard[0]["win_rate"] if leaderboard else None,
        "best_closed_trades": leaderboard[0]["closed_trades"] if leaderboard else None,
        "target_met": bool(target_leaders),
        "target_candidate": target_leaders[0]["candidate_id"] if target_leaders else None,
        "target_average_return": target_leaders[0]["average_return"] if target_leaders else None,
    }, ensure_ascii=False))


def _mutate(base: dict[str, Any], rng: random.Random, profile: str = "balanced") -> dict[str, Any]:
    params = dict(base)
    if profile == "sample-return-exit":
        spaces: dict[str, list[Any]] = {
            "daily_trend_mode": ["loose", "price_above_ma60"],
            "min_daily_momentum_pct": [0.0, 0.015, 0.03, 0.04],
            "min_volume_ratio": [0.75, 0.85, 0.9, 1.0],
            "min_ma77_ratio": [0.975, 0.985, 0.995],
            "min_ma77_slope": [-0.003, -0.001, 0.0],
            "pullback_lookback": [6, 8, 10, 12],
            "pullback_ma_pct": [0.02, 0.035, 0.05, 0.07],
            "max_chase_pct": [0.05, 0.065, 0.08],
            "min_macd_recover_bars": [2, 3, 4],
            "macd_floor_pct": [-0.006, -0.003, 0.0],
            "min_close_position": [0.48, 0.55, 0.62],
            "target_pct": [0.08, 0.095, 0.11],
            "stop_loss_pct": [0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.018, 0.026, 0.035],
            "time_stop_bars": [9, 11, 13],
            "min_profit_after_time_pct": [0.0, 0.012, 0.024],
            "macd_exit_floor_pct": [-0.012, -0.008, -0.004],
            "max_hold_bars": [12, 14, 18],
        }
    elif profile == "high-return-exit":
        spaces: dict[str, list[Any]] = {
            "daily_trend_mode": ["strict", "loose"],
            "min_daily_momentum_pct": [0.015, 0.03, 0.04],
            "min_volume_ratio": [0.9, 1.0, 1.08],
            "min_ma77_ratio": [0.985, 0.995],
            "min_ma77_slope": [-0.001, 0.0],
            "pullback_lookback": [6, 8, 10],
            "pullback_ma_pct": [0.02, 0.035, 0.05],
            "max_chase_pct": [0.035, 0.05, 0.065],
            "min_macd_recover_bars": [2, 3, 4],
            "macd_floor_pct": [-0.006, -0.003, 0.0],
            "min_close_position": [0.55, 0.62, 0.68],
            "target_pct": [0.08, 0.095, 0.11, 0.13],
            "stop_loss_pct": [0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.018, 0.026, 0.035],
            "time_stop_bars": [7, 9, 11, 13],
            "min_profit_after_time_pct": [0.0, 0.012, 0.024],
            "macd_exit_floor_pct": [-0.012, -0.008, -0.004],
            "max_hold_bars": [10, 12, 14, 18],
        }
    else:
        spaces = {
        "daily_trend_mode": ["strict", "loose", "price_above_ma60"],
        "min_daily_momentum_pct": [0.0, 0.015, 0.03, 0.04, 0.055],
        "min_volume_ratio": [0.75, 0.9, 1.0, 1.08, 1.18],
        "min_ma77_ratio": [0.965, 0.975, 0.985, 0.995],
        "min_ma77_slope": [-0.006, -0.003, -0.001, 0.0],
        "pullback_lookback": [4, 6, 8, 10],
        "pullback_ma_pct": [0.02, 0.035, 0.05, 0.07, 0.09],
        "max_chase_pct": [0.035, 0.05, 0.065, 0.08],
        "min_macd_recover_bars": [1, 2, 3, 4],
        "macd_floor_pct": [-0.01, -0.006, -0.003, 0.0],
        "min_close_position": [0.42, 0.48, 0.55, 0.62],
        "target_pct": [0.055, 0.065, 0.08, 0.095, 0.11],
        "stop_loss_pct": [0.024, 0.032, 0.04, 0.05],
        "trailing_activation_pct": [0.04, 0.055, 0.07, 0.09],
        "trailing_giveback_pct": [0.018, 0.026, 0.035, 0.045],
        "time_stop_bars": [5, 7, 9, 11, 13],
        "min_profit_after_time_pct": [-0.01, 0.0, 0.012, 0.024],
        "macd_exit_floor_pct": [-0.012, -0.008, -0.004, 0.0],
        "max_hold_bars": [8, 10, 12, 14, 18],
        }
    for key, values in spaces.items():
        params[key] = rng.choice(values)
    return params


if __name__ == "__main__":
    main()
