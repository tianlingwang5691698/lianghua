from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_60m_main_wave_pool import rank_60m_main_wave_pool
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the intersection of 60m fit classification and 15m lead scoring.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--fit-artifact", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_symbol_fit_classification.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--pool-top", type=int, default=40)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_lead_intersection_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    fit_artifact = json.loads(args.fit_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    pool = rank_60m_main_wave_pool(args.market_cache_dir, top=args.pool_top)
    groups = intersection_groups(fit_artifact, pool)
    rows = [
        _validate_group(base, period, name, symbols, args.market_cache_dir, args.limit, target)
        for name, symbols in groups.items()
    ]
    rows = [row for row in rows if row is not None]
    best = _best_result(rows)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_fit_lead_intersection_validation",
        "source": str(args.source),
        "fit_artifact": str(args.fit_artifact),
        "period": period,
        "pool": pool,
        "groups": groups,
        "rows": rows,
        "best": best,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "groups": groups,
        "best_group": best["group"] if best else None,
        "best_average_return": best["average_return"] if best else None,
        "best_win_rate": best["win_rate"] if best else None,
        "best_closed_trades": best["closed_trades"] if best else None,
        "best_target_met": best["target_met"] if best else None,
    }, ensure_ascii=False))


def intersection_groups(fit_artifact: dict[str, object], pool: list[dict[str, object]]) -> dict[str, list[str]]:
    fit_symbols = {str(symbol) for symbol in fit_artifact.get("fit_symbols", []) if symbol}
    watch_symbols = {str(symbol) for symbol in fit_artifact.get("watch_symbols", []) if symbol}
    lead_symbols = {str(row["symbol"]) for row in pool if bool(row.get("lead_15m_ok"))}
    ranked_lead_symbols = [str(row["symbol"]) for row in pool if bool(row.get("lead_15m_ok"))]
    return {
        "fit_and_15m_lead": [symbol for symbol in ranked_lead_symbols if symbol in fit_symbols],
        "watch_and_15m_lead": [symbol for symbol in ranked_lead_symbols if symbol in watch_symbols],
    }


def _validate_group(
    base: StrategyCandidate,
    period: str,
    group: str,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> dict[str, object] | None:
    if not symbols:
        return {
            "group": group,
            "symbols": [],
            "target_met": False,
            "average_return": 0.0,
            "win_rate": 0.0,
            "closed_trades": 0.0,
            "reason": "empty_intersection",
        }
    candidate = StrategyCandidate(
        id=f"{base.id}_{group}",
        description=f"{base.description} {group}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=symbols,
        params=base.params,
    )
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
        "group": group,
        "symbols": symbols,
        "target_met": _target_met(
            summary,
            target.target_return,
            target.min_closed_trades,
            target.target_win_rate,
            target.max_holding_days,
        ),
    }


def _best_result(rows: list[dict[str, object]]) -> dict[str, object] | None:
    non_empty = [row for row in rows if row.get("reason") != "empty_intersection"]
    if not non_empty:
        return None
    return sorted(
        non_empty,
        key=lambda row: (
            bool(row.get("target_met")),
            float(row.get("average_return") or 0),
            float(row.get("win_rate") or 0),
            float(row.get("closed_trades") or 0),
        ),
        reverse=True,
    )[0]


if __name__ == "__main__":
    main()
