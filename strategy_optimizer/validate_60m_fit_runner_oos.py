from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any, Callable

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _target_for_period


DEFAULT_FIT_ARTIFACT = DEFAULT_ARTIFACTS_DIR / "60m_runner_symbol_fit_classification.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run out-of-sample checks for the leading 60m fit-pool runner.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--fit-artifact", type=Path, default=DEFAULT_FIT_ARTIFACT)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_oos_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    fit_artifact = json.loads(args.fit_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    fit_symbols = fit_symbols_from_artifact(fit_artifact, source, base)
    watch_symbols = [
        str(symbol)
        for symbol in fit_artifact.get("watch_symbols", [])
        if str(symbol) not in set(fit_symbols)
    ][:8]
    scenarios = [
        _validate_scenario(base, period, "fit_full_reference", fit_symbols, _cache_loader(args.market_cache_dir, args.limit, None), target),
        _validate_scenario(base, period, "fit_first_70pct_time", fit_symbols, _cache_loader(args.market_cache_dir, args.limit, (0.0, 0.7)), target),
        _validate_scenario(base, period, "fit_last_30pct_time_oos", fit_symbols, _cache_loader(args.market_cache_dir, args.limit, (0.7, 1.0)), target),
        _validate_scenario(base, period, "watch_symbols_oos", watch_symbols, _cache_loader(args.market_cache_dir, args.limit, None), target),
    ]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_fit_runner_oos_validation",
        "source": str(args.source),
        "fit_artifact": str(args.fit_artifact),
        "period": period,
        "fit_symbols": fit_symbols,
        "watch_symbols": watch_symbols,
        "scenarios": scenarios,
        "oos_pass": _oos_pass(scenarios),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "oos_pass": payload["oos_pass"],
        "scenarios": [
            {
                "scenario": row["scenario"],
                "average_return": row["average_return"],
                "win_rate": row["win_rate"],
                "closed_trades": row["closed_trades"],
                "target_met": row["target_met"],
            }
            for row in scenarios
        ],
    }, ensure_ascii=False))


def _validate_scenario(
    base: StrategyCandidate,
    period: str,
    scenario: str,
    symbols: list[str],
    load_bars: Callable[[str, str], list[dict[str, Any]]],
    target: object,
) -> dict[str, object]:
    candidate = StrategyCandidate(
        id=f"{base.id}_{scenario}",
        description=f"{base.description} {scenario}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=symbols,
        params=base.params,
    )
    result = validate_candidate(candidate, load_bars, None)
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
        "scenario": scenario,
        "symbols": symbols,
        "target_met": _target_met(
            summary,
            target.target_return,
            target.min_closed_trades,
            target.target_win_rate,
            target.max_holding_days,
        ),
    }


def _cache_loader(
    market_cache_dir: Path,
    limit: int,
    fraction: tuple[float, float] | None,
) -> Callable[[str, str], list[dict[str, Any]]]:
    def load(symbol: str, period: str) -> list[dict[str, Any]]:
        path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
        if not path.exists():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        rows = [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []
        rows = rows[-limit:]
        return split_rows_by_fraction(rows, fraction) if fraction is not None else rows

    return load


def split_rows_by_fraction(rows: list[dict[str, Any]], fraction: tuple[float, float] | None) -> list[dict[str, Any]]:
    if fraction is None:
        return rows
    start, end = fraction
    size = len(rows)
    left = max(0, min(size, int(size * start)))
    right = max(left, min(size, int(size * end)))
    return rows[left:right]


def fit_symbols_from_artifact(
    fit_artifact: dict[str, Any],
    source: dict[str, Any],
    base: StrategyCandidate,
) -> list[str]:
    symbols = fit_artifact.get("fit_symbols") or source.get("symbols") or base.symbols
    return [str(symbol) for symbol in symbols]


def _oos_pass(rows: list[dict[str, object]]) -> bool:
    required = {"fit_last_30pct_time_oos", "watch_symbols_oos"}
    by_name = {str(row["scenario"]): row for row in rows}
    return all(bool(by_name.get(name, {}).get("target_met")) for name in required)


if __name__ == "__main__":
    main()
