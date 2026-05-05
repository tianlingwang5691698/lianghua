from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from app.api.data import bars as market_bars

from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Karpathy-style local search for intraday short_quick_v1 return.")
    parser.add_argument("--period", choices=["30m", "60m"], default="60m")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--trials", type=int, default=160)
    parser.add_argument("--random-symbols", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20260505)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--profile", choices=["balanced", "high-return", "success-rate"], default="balanced")
    parser.add_argument("--target-return", type=float, default=0.08)
    parser.add_argument("--target-win-rate", type=float, default=0.55)
    parser.add_argument("--min-closed-trades", type=float, default=5.0)
    parser.add_argument("--write-best", type=Path, default=None)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    symbols = _sample_symbols(args.market_cache_dir, args.period, args.random_symbols, rng)
    leaderboard = []
    for trial in range(args.trials):
        candidate = _build_candidate(trial, args.period, symbols, rng, args.profile)
        result = validate_candidate(
            candidate,
            lambda symbol, period: market_bars(symbol=symbol, period=period, limit=args.limit),
            None,
        )
        summary = _summary(
            result,
            candidate.params,
            target_return=args.target_return,
            target_win_rate=args.target_win_rate,
            min_closed_trades=args.min_closed_trades,
        )
        leaderboard.append(summary)

    leaderboard.sort(key=lambda row: float(row["objective_score"]), reverse=True)
    target_leaders = [
        row for row in leaderboard
        if _target_met(row, args.target_return, args.min_closed_trades, args.target_win_rate)
    ]
    write_row = target_leaders[0] if target_leaders else (leaderboard[0] if leaderboard else None)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": f"research_only_{args.period}_return_local_search",
        "period": args.period,
        "seed": args.seed,
        "trials": args.trials,
        "profile": args.profile,
        "symbols": symbols,
        "ranking_rule": "primary average_return, then profit_factor/win_rate, with drawdown/holding/sample penalties",
        "best": leaderboard[0] if leaderboard else None,
        "target_return": args.target_return,
        "min_closed_trades": args.min_closed_trades,
        "target_win_rate": args.target_win_rate,
        "target_met": bool(target_leaders),
        "target_best": target_leaders[0] if target_leaders else None,
        "target_leaders": target_leaders[:10],
        "leaderboard": leaderboard[:50],
    }
    output_path = args.artifacts_dir / f"{args.period}_return_optimizer.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_best and write_row:
        args.write_best.parent.mkdir(parents=True, exist_ok=True)
        args.write_best.write_text(json.dumps(_candidate_file_payload(write_row, args.write_best.stem), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "best_candidate": payload["best"]["candidate_id"] if payload["best"] else None,
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "target_met": payload["target_met"],
    }, ensure_ascii=False))


def _sample_symbols(market_cache_dir: Path, period: str, random_symbols: int, rng: random.Random) -> list[str]:
    pool = _symbols_with_periods(market_cache_dir, [period])
    if not pool:
        return []
    return sorted(rng.sample(pool, min(random_symbols, len(pool))))


def _build_candidate(trial: int, period: str, symbols: list[str], rng: random.Random, profile: str) -> StrategyCandidate:
    setup = rng.choice(_setup_space())
    spaces = _search_spaces(profile)
    params: dict[str, Any] = {
        "breakout_lookback": rng.choice([8, 10, 12, 14, 16, 20]),
        "min_volume_ratio": rng.choice([1.0, 1.08, 1.15, 1.25, 1.38, 1.55]),
        "target_pct": rng.choice(spaces["target_pct"]),
        "stop_loss_pct": rng.choice(spaces["stop_loss_pct"]),
        "trailing_activation_pct": rng.choice(spaces["trailing_activation_pct"]),
        "trailing_giveback_pct": rng.choice(spaces["trailing_giveback_pct"]),
        "breakeven_activation_pct": rng.choice(spaces["breakeven_activation_pct"]),
        "breakeven_floor_pct": rng.choice(spaces["breakeven_floor_pct"]),
        "momentum_exit_min_return_pct": rng.choice(spaces["momentum_exit_min_return_pct"]),
        "max_hold_bars": rng.choice(spaces["max_hold_bars"]),
        "pullback_lookback": rng.choice(spaces["pullback_lookback"]),
        "pullback_ma_pct": rng.choice(spaces["pullback_ma_pct"]),
        "momentum_lookback": rng.choice(spaces["momentum_lookback"]),
        "min_momentum_pct": rng.choice(spaces["min_momentum_pct"]),
        "max_momentum_pct": rng.choice(spaces["max_momentum_pct"]),
        "min_macd_hist_pct": rng.choice(spaces["min_macd_hist_pct"]),
        "entry_filters": rng.choice(_entry_filter_space()),
        **setup,
    }
    candidate_id = f"karpathy_{period}_{profile.replace('-', '_')}_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 short_quick_v1 profile={profile} trial={trial}",
        strategy="short_quick_v1",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _search_spaces(profile: str) -> dict[str, list[float | int]]:
    if profile == "high-return":
        return {
            "target_pct": [0.08, 0.095, 0.11, 0.14],
            "stop_loss_pct": [0.024, 0.03, 0.04, 0.055],
            "trailing_activation_pct": [0.055, 0.07, 0.085],
            "trailing_giveback_pct": [0.025, 0.035, 0.05],
            "breakeven_activation_pct": [0.0, 0.035, 0.05],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.04, 0.055, 0.07],
            "max_hold_bars": [10, 12, 16, 20],
            "pullback_lookback": [0, 6, 8],
            "pullback_ma_pct": [0.006, 0.012, 0.02],
            "momentum_lookback": [0, 4, 6, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012],
            "max_momentum_pct": [0.08, 0.12, 0.18],
            "min_macd_hist_pct": [-0.004, -0.001, 0.0],
        }
    if profile == "success-rate":
        return {
            "target_pct": [0.018, 0.024, 0.032, 0.04, 0.05],
            "stop_loss_pct": [0.01, 0.012, 0.016, 0.02, 0.024],
            "trailing_activation_pct": [0.018, 0.024, 0.032],
            "trailing_giveback_pct": [0.008, 0.012, 0.018],
            "breakeven_activation_pct": [0.0, 0.018, 0.024, 0.032],
            "breakeven_floor_pct": [0.0, 0.004, 0.008, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.018],
            "max_hold_bars": [4, 5, 6, 8, 10],
            "pullback_lookback": [0, 4, 6, 8],
            "pullback_ma_pct": [0.006, 0.012, 0.02],
            "momentum_lookback": [0, 4, 6, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.006],
            "max_momentum_pct": [0.04, 0.07, 0.1, 0.14],
            "min_macd_hist_pct": [-0.004, -0.001, 0.0],
        }
    return {
        "target_pct": [0.024, 0.032, 0.04, 0.05, 0.065],
        "stop_loss_pct": [0.012, 0.016, 0.02, 0.024, 0.03],
        "trailing_activation_pct": [0.015],
        "trailing_giveback_pct": [0.012],
        "breakeven_activation_pct": [0.0],
        "breakeven_floor_pct": [0.0],
        "momentum_exit_min_return_pct": [-1.0],
        "max_hold_bars": [4, 5, 6, 7, 8],
        "pullback_lookback": [0],
        "pullback_ma_pct": [0.0],
        "momentum_lookback": [0],
        "min_momentum_pct": [-1.0],
        "max_momentum_pct": [1.0],
        "min_macd_hist_pct": [-1.0],
    }


def _setup_space() -> list[dict[str, float | int]]:
    rows = []
    for consolidation_bars in (4, 5, 6, 8):
        for max_range in (0.09, 0.11, 0.13, 0.16):
            for min_close in (0.52, 0.56, 0.60, 0.64):
                rows.append({
                    "consolidation_bars": consolidation_bars,
                    "max_consolidation_range_pct": max_range,
                    "min_close_position": min_close,
                    "max_upper_shadow_pct": 0.024 if min_close >= 0.60 else 0.034,
                    "max_chase_pct": 0.045 if max_range <= 0.11 else 0.065,
                    "min_reclaim_pct": -0.001 if consolidation_bars <= 5 else 0.0,
                    "slope_bars": 3 if min_close >= 0.60 else 2,
                    "min_ma13_slope": 0.001 if min_close >= 0.60 else 0.0,
                    "min_ma34_slope": 0.0 if max_range <= 0.11 else -0.002,
                })
    return rows


def _entry_filter_space() -> list[dict[str, float]]:
    return [
        {},
        {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.05},
        {"min_trend_strength": 0.012, "min_volume_ratio": 1.0, "max_chase_pct": 0.045},
        {"min_trend_strength": 0.018, "min_volume_ratio": 1.08, "max_chase_pct": 0.038},
    ]


def _summary(
    result: dict[str, object],
    params: dict[str, Any],
    *,
    target_return: float = 0.08,
    target_win_rate: float = 0.55,
    min_closed_trades: float = 5.0,
) -> dict[str, object]:
    cases = [case for case in result.get("cases", []) if isinstance(case, dict)]
    closed_trades = _average(cases, "closed_trades")
    average_return = _average(cases, "average_return")
    profit_factor = _average(cases, "profit_factor")
    win_rate = _average(cases, "win_rate")
    max_drawdown = _average(cases, "max_drawdown")
    average_holding_days = _average(cases, "average_holding_days")
    qualified_cases = sum(1 for case in cases if bool(case.get("qualified")))
    objective_score = _objective_score(
        average_return=average_return,
        profit_factor=profit_factor,
        win_rate=win_rate,
        max_drawdown=max_drawdown,
        average_holding_days=average_holding_days,
        closed_trades=closed_trades,
        qualified_cases=qualified_cases,
        target_return=target_return,
        target_win_rate=target_win_rate,
        min_closed_trades=min_closed_trades,
    )
    return {
        "candidate_id": result["candidate_id"],
        "description": result["description"],
        "strategy": result["strategy"],
        "playbook": result["playbook"],
        "period": str(cases[0].get("period", "")) if cases else "",
        "objective_score": objective_score,
        "average_score": result["average_score"],
        "closed_trades": closed_trades,
        "win_rate": win_rate,
        "average_return": average_return,
        "profit_factor": profit_factor,
        "max_drawdown": max_drawdown,
        "average_holding_days": average_holding_days,
        "qualified_cases": qualified_cases,
        "case_count": len(cases),
        "params": params,
    }


def _objective_score(
    *,
    average_return: float,
    profit_factor: float,
    win_rate: float,
    max_drawdown: float,
    average_holding_days: float,
    closed_trades: float,
    qualified_cases: int,
    target_return: float = 0.08,
    target_win_rate: float = 0.55,
    min_closed_trades: float = 5.0,
) -> float:
    sample_penalty = max(min_closed_trades - closed_trades, 0.0) * 12.0
    qualified_penalty = max(min_closed_trades - qualified_cases, 0.0) * 1.0
    holding_penalty = max(average_holding_days - 6.0, 0.0) * 2.0
    negative_penalty = 20.0 if average_return <= 0 else 0.0
    target_gap_penalty = max(target_return - average_return, 0.0) * 180.0
    win_rate_gap_penalty = max(target_win_rate - win_rate, 0.0) * 18.0
    return round(
        average_return * 1400.0
        + profit_factor * 1.8
        + win_rate * 10.0
        + qualified_cases * 0.25
        - max_drawdown * 70.0
        - sample_penalty
        - qualified_penalty
        - holding_penalty
        - negative_penalty
        - target_gap_penalty
        - win_rate_gap_penalty,
        4,
    )


def _target_met(row: dict[str, object], target_return: float, min_closed_trades: float, target_win_rate: float = 0.0) -> bool:
    return (
        float(row.get("average_return") or 0) >= target_return
        and float(row.get("closed_trades") or 0) >= min_closed_trades
        and float(row.get("win_rate") or 0) >= target_win_rate
    )


def _candidate_file_payload(row: dict[str, object], candidate_id: str) -> dict[str, object]:
    return {
        "id": candidate_id,
        "description": f"{row['period']}收益率局部搜索最优候选，来源 {row['candidate_id']}",
        "strategy": "short_quick_v1",
        "playbook": "intraday_quick",
        "periods": [str(row["period"])],
        "symbols": [],
        "params": row["params"],
    }


def _average(rows: list[dict[str, object]], key: str) -> float:
    return round(sum(float(row.get(key) or 0) for row in rows) / max(len(rows), 1), 4)


if __name__ == "__main__":
    main()
