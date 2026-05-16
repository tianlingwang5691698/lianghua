from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune protective exits for the current 60m multi-timeframe best row.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_multitimeframe_pool_tuning.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-trials", type=int, default=160)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_protective_exit_tuning.json")
    args = parser.parse_args()

    artifact = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(artifact)
    target = _target_for_period(period)
    rows = []
    for trial, overrides in enumerate(_protective_grid()[: max(args.max_trials, 0)], start=1):
        candidate = StrategyCandidate(
            id=f"{base.id}_protect_{trial:04d}",
            description=f"{base.description} protective-exit trial={trial}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=base.periods,
            symbols=base.symbols,
            params={**base.params, **overrides},
        )
        result = validate_candidate(candidate, _local_cache_loader(args.market_cache_dir, args.limit), None)
        summary = _summary(
            result,
            candidate.params,
            target_return=target.target_return,
            target_win_rate=target.target_win_rate,
            min_closed_trades=target.min_closed_trades,
            max_holding_days=target.max_holding_days,
        )
        rows.append({
            **{key: value for key, value in summary.items() if key != "params"},
            "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
            "params": candidate.params,
        })
    rows.sort(key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["win_rate"]), float(row["closed_trades"])), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_protective_exit_tuning",
        "source": str(args.source),
        "base_candidate_id": base.id,
        "symbols": base.symbols,
        "period": period,
        "trials": len(rows),
        "best": rows[0] if rows else None,
        "target_met": [row for row in rows if bool(row["target_met"])],
        "leaderboard": rows[:25],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "trials": len(rows),
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_win_rate": payload["best"]["win_rate"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "target_count": len(payload["target_met"]),
    }, ensure_ascii=False))


def _protective_grid() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = [{}]
    for breakeven in [0.018, 0.024, 0.03]:
        for floor in [0.0, 0.004, 0.008, 0.012]:
            rows.append({"breakeven_activation_pct": breakeven, "breakeven_floor_pct": floor})
    for lock_at in [0.035, 0.045, 0.055]:
        for lock_floor in [0.008, 0.012, 0.018, 0.024]:
            rows.append({"profit_lock_activation_pct": lock_at, "profit_lock_floor_pct": lock_floor})
    for trailing in [0.03, 0.04, 0.05, 0.065]:
        for giveback in [0.01, 0.014, 0.018, 0.026]:
            rows.append({"trailing_activation_pct": trailing, "trailing_giveback_pct": giveback})
    for stop in [0.014, 0.018, 0.022, 0.026]:
        for failure_return in [-0.008, -0.004, 0.0]:
            rows.append({
                "stop_loss_pct": stop,
                "early_failure_bars": 2,
                "early_failure_return_pct": failure_return,
                "early_failure_peak_pct": 0.018,
            })
    for breakeven, lock_at, lock_floor, trailing, giveback in [
        (0.018, 0.035, 0.012, 0.035, 0.014),
        (0.024, 0.045, 0.018, 0.04, 0.018),
        (0.03, 0.055, 0.024, 0.05, 0.026),
        (0.018, 0.045, 0.012, 0.05, 0.018),
    ]:
        rows.append({
            "breakeven_activation_pct": breakeven,
            "breakeven_floor_pct": 0.006,
            "profit_lock_activation_pct": lock_at,
            "profit_lock_floor_pct": lock_floor,
            "trailing_activation_pct": trailing,
            "trailing_giveback_pct": giveback,
        })
    return rows


if __name__ == "__main__":
    main()
