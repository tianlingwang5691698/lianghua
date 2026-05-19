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
    parser = argparse.ArgumentParser(description="Validate the leading 60m strategy on the 15m-weighted 60m setup pool.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--widths", nargs="*", type=int, default=[3, 6, 9, 12])
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_15m_weighted_pool_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    max_width = max(args.widths) if args.widths else 0
    pool = rank_60m_main_wave_pool(args.market_cache_dir, top=max_width)
    rows = [
        _validate_width(base, period, pool, width, args.market_cache_dir, args.limit, target)
        for width in args.widths
    ]
    best = best_pool_result(rows)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_15m_weighted_pool_validation",
        "source": str(args.source),
        "period": period,
        "pool": pool,
        "rows": rows,
        "best": best,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "best_width": best["width"] if best else None,
        "best_average_return": best["average_return"] if best else None,
        "best_win_rate": best["win_rate"] if best else None,
        "best_closed_trades": best["closed_trades"] if best else None,
        "best_target_met": best["target_met"] if best else None,
    }, ensure_ascii=False))


def _validate_width(
    base: StrategyCandidate,
    period: str,
    pool: list[dict[str, object]],
    width: int,
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> dict[str, object]:
    selected = pool[: max(width, 0)]
    symbols = [str(row["symbol"]) for row in selected]
    candidate = StrategyCandidate(
        id=f"{base.id}_15m_weighted_top{width}",
        description=f"{base.description} 15m-weighted 60m setup pool top{width}",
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
        "width": width,
        "symbols": symbols,
        "target_met": _target_met(
            summary,
            target.target_return,
            target.min_closed_trades,
            target.target_win_rate,
            target.max_holding_days,
        ),
    }


def best_pool_result(rows: list[dict[str, object]]) -> dict[str, object] | None:
    if not rows:
        return None
    return sorted(
        rows,
        key=lambda row: (
            bool(row.get("target_met")),
            float(row.get("average_return") or 0),
            float(row.get("win_rate") or 0),
            float(row.get("closed_trades") or 0),
            int(row.get("width") or 0),
        ),
        reverse=True,
    )[0]


if __name__ == "__main__":
    main()
