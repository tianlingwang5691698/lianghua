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
    parser = argparse.ArgumentParser(description="Validate 15m early-warning as a filter for the leading 60m candidate.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_15m_lead_filter_tuning.json")
    args = parser.parse_args()

    artifact = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(artifact)
    target = _target_for_period(period)
    rows = []
    for trial, filters in enumerate(_lead_filter_grid(), start=1):
        candidate = StrategyCandidate(
            id=f"{base.id}_15m_lead_{trial:04d}",
            description=f"{base.description} 15m lead-filter trial={trial}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=base.periods,
            symbols=base.symbols,
            params={**base.params, "entry_filters": filters},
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
        "mode": "research_only_60m_15m_lead_filter_tuning",
        "source": str(args.source),
        "symbols": base.symbols,
        "period": period,
        "trials": len(rows),
        "best": rows[0] if rows else None,
        "target_met": [row for row in rows if bool(row["target_met"])],
        "leaderboard": rows,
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


def _lead_filter_grid() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for lookback_hours in [4, 8, 16, 24]:
        for min_score in [0, 8, 12, 16]:
            for min_momentum in [0.0, 0.002, 0.004]:
                for min_volume in [0.75, 0.9, 1.05]:
                    rows.append({
                        "lead_context_period": "15m",
                        "lead_context_lookback_hours": lookback_hours,
                        "min_lead_context_score": min_score,
                        "min_lead_context_momentum_pct": min_momentum,
                        "min_lead_context_volume_ratio": min_volume,
                    })
    return rows


if __name__ == "__main__":
    main()
