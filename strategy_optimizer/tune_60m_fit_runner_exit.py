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
    parser = argparse.ArgumentParser(description="Tune runner exits for the 60m fit-symbol pool.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_entry_confirmation_protective_exit_tuning.json")
    parser.add_argument("--fit-artifact", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_symbol_fit_classification.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-trials", type=int, default=240)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    fit_artifact = json.loads(args.fit_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    fit_symbols = [str(symbol) for symbol in fit_artifact.get("fit_symbols", [])]
    target = _target_for_period(period)
    rows = []
    for trial, overrides in enumerate(_runner_grid()[: max(args.max_trials, 0)], start=1):
        candidate = StrategyCandidate(
            id=f"{base.id}_fit_runner_{trial:04d}",
            description=f"{base.description} fit-pool runner trial={trial}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=base.periods,
            symbols=fit_symbols,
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
        "mode": "research_only_60m_fit_runner_exit_tuning",
        "source": str(args.source),
        "fit_artifact": str(args.fit_artifact),
        "symbols": fit_symbols,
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
        "symbols": fit_symbols,
        "trials": len(rows),
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_win_rate": payload["best"]["win_rate"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "target_count": len(payload["target_met"]),
    }, ensure_ascii=False))


def _runner_grid() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = [{}]
    for target in [0.08, 0.10, 0.12, 0.14, 0.16, 0.18]:
        for max_hold in [12, 16, 20]:
            rows.append({"target_pct": target, "max_hold_bars": max_hold})
    for trailing, giveback in [(0.05, 0.014), (0.065, 0.018), (0.08, 0.026), (0.10, 0.035), (0.12, 0.045)]:
        for target in [0.08, 0.10, 0.12, 0.14, 0.16]:
            rows.append({
                "target_pct": target,
                "trailing_activation_pct": trailing,
                "trailing_giveback_pct": giveback,
                "max_hold_bars": 16,
            })
    for breakeven, floor in [(0.018, 0.0), (0.024, 0.006), (0.03, 0.012), (0.04, 0.018)]:
        for target in [0.08, 0.10]:
            rows.append({
                "target_pct": target,
                "breakeven_activation_pct": breakeven,
                "breakeven_floor_pct": floor,
                "max_hold_bars": 16,
            })
    for stop in [0.014, 0.018, 0.022]:
        for target in [0.08, 0.10, 0.12, 0.14, 0.16]:
            rows.append({
                "target_pct": target,
                "stop_loss_pct": stop,
                "trailing_activation_pct": 0.08,
                "trailing_giveback_pct": 0.026,
                "max_hold_bars": 20,
            })
    for target, trailing, giveback, breakeven, floor, max_hold in [
        (0.08, 0.065, 0.018, 0.024, 0.006, 16),
        (0.10, 0.08, 0.026, 0.03, 0.012, 20),
        (0.12, 0.10, 0.035, 0.04, 0.018, 20),
        (0.14, 0.12, 0.045, 0.04, 0.018, 20),
        (0.145, 0.12, 0.045, 0.04, 0.018, 20),
        (0.146, 0.12, 0.045, 0.04, 0.018, 20),
        (0.147, 0.12, 0.045, 0.04, 0.018, 20),
        (0.148, 0.12, 0.045, 0.04, 0.018, 20),
        (0.15, 0.12, 0.045, 0.04, 0.018, 20),
        (0.155, 0.12, 0.045, 0.04, 0.018, 20),
        (0.15, 0.12, 0.05, 0.04, 0.018, 24),
        (0.155, 0.12, 0.05, 0.04, 0.018, 24),
        (0.16, 0.12, 0.045, 0.04, 0.018, 20),
    ]:
        rows.append({
            "target_pct": target,
            "trailing_activation_pct": trailing,
            "trailing_giveback_pct": giveback,
            "breakeven_activation_pct": breakeven,
            "breakeven_floor_pct": floor,
            "max_hold_bars": max_hold,
        })
    return rows


if __name__ == "__main__":
    main()
