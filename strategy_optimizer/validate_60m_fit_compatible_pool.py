from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate expanded fit-compatible pools for the leading 60m runner.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--fit-artifact", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_runner_symbol_fit_classification.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_compatible_pool_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    fit_artifact = json.loads(args.fit_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    rows = [row for row in fit_artifact.get("rows", []) if isinstance(row, dict)]
    target = _target_for_period(period)
    groups = compatible_pool_groups(rows)
    results = [
        _validate_group(base, period, name, symbols, args.market_cache_dir, args.limit, target)
        for name, symbols in groups.items()
        if symbols
    ]
    best = max(results, key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["closed_trades"])), default=None)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_fit_compatible_pool_validation",
        "source": str(args.source),
        "fit_artifact": str(args.fit_artifact),
        "period": period,
        "groups": [{"name": name, "symbols": symbols} for name, symbols in groups.items()],
        "results": results,
        "best": best,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "best": _compact_result(best) if best else None,
        "results": [_compact_result(row) for row in results],
    }, ensure_ascii=False))


def compatible_pool_groups(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    return {
        "fit_only": _symbols_by_rule(rows, labels={"fit"}),
        "fit_plus_watch": _symbols_by_rule(rows, labels={"fit", "watch"}),
        "compatible_quality": _symbols_by_rule(
            rows,
            min_return=0.023,
            min_win_rate=0.5,
            min_trades=2,
            max_drawdown=0.025,
        ),
        "compatible_balanced": _symbols_by_rule(
            rows,
            min_return=0.017,
            min_win_rate=0.5,
            min_trades=2,
            max_drawdown=0.03,
        ),
        "compatible_broad": _symbols_by_rule(
            rows,
            min_return=0.0,
            min_win_rate=0.45,
            min_trades=1,
            max_drawdown=0.04,
        ),
    }


def _symbols_by_rule(
    rows: list[dict[str, Any]],
    *,
    labels: set[str] | None = None,
    min_return: float | None = None,
    min_win_rate: float | None = None,
    min_trades: float | None = None,
    max_drawdown: float | None = None,
) -> list[str]:
    symbols: list[str] = []
    for row in rows:
        symbol = str(row.get("symbol") or "")
        if not symbol:
            continue
        if labels is not None:
            if str(row.get("fit")) not in labels:
                continue
        elif not _passes_metrics(row, min_return, min_win_rate, min_trades, max_drawdown):
            continue
        if symbol not in symbols:
            symbols.append(symbol)
    return symbols


def _passes_metrics(
    row: dict[str, Any],
    min_return: float | None,
    min_win_rate: float | None,
    min_trades: float | None,
    max_drawdown: float | None,
) -> bool:
    if str(row.get("fit")) == "no_signal":
        return False
    avg_return = float(row.get("average_return") or 0)
    win_rate = float(row.get("win_rate") or 0)
    trades = float(row.get("closed_trades") or 0)
    drawdown = float(row.get("max_drawdown") or 0)
    return (
        (min_return is None or avg_return >= min_return)
        and (min_win_rate is None or win_rate >= min_win_rate)
        and (min_trades is None or trades >= min_trades)
        and (max_drawdown is None or drawdown <= max_drawdown)
    )


def _validate_group(
    base: StrategyCandidate,
    period: str,
    name: str,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> dict[str, object]:
    candidate = StrategyCandidate(
        id=f"{base.id}_{name}",
        description=f"{base.description} {name}",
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
        "group": name,
        "symbols": symbols,
        "symbol_count": len(symbols),
        "target_met": _target_met(
            summary,
            target.target_return,
            target.min_closed_trades,
            target.target_win_rate,
            target.max_holding_days,
        ),
    }


def _compact_result(row: dict[str, object] | None) -> dict[str, object] | None:
    if row is None:
        return None
    return {
        "group": row["group"],
        "symbol_count": row["symbol_count"],
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


if __name__ == "__main__":
    main()
