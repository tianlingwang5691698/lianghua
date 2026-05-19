from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_60m_runner_similar_symbols import average_features
from strategy_optimizer.rank_60m_runner_similar_symbols import combined_score
from strategy_optimizer.rank_60m_runner_similar_symbols import entry_feature_samples
from strategy_optimizer.rank_60m_runner_similar_symbols import feedback_score
from strategy_optimizer.rank_60m_runner_similar_symbols import similarity_score
from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_60m_fit_runner_oos import _cache_loader, _validate_scenario
from strategy_optimizer.validate_60m_fit_runner_oos import split_rows_by_fraction
from strategy_optimizer.validate_multi_timeframe_early_pool import _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Walk-forward validate 60m runner pool selection.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--top-widths", nargs="*", type=int, default=[3, 5, 8, 12])
    parser.add_argument(
        "--rolling-windows",
        nargs="*",
        default=["0.0:0.5:0.5:0.7", "0.1:0.6:0.6:0.8", "0.2:0.7:0.7:0.9", "0.3:0.8:0.8:1.0"],
        help="Rolling train/test fractions as train_start:train_end:test_start:test_end.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_walk_forward_pool_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    universe = [symbol for symbol in research_symbols(args.themes) if not _is_market_index(symbol)]
    robust_symbols = [str(symbol) for symbol in source.get("symbols", base.symbols)]
    prototype = train_prototype(base, period, robust_symbols, args.market_cache_dir, args.limit)
    rows = rank_walk_forward_symbols(base, period, prototype, universe, args.market_cache_dir, args.limit, target)
    validations = validate_forward_widths(base, period, rows, args.top_widths, args.market_cache_dir, args.limit, target)
    rolling_windows = parse_rolling_windows(args.rolling_windows)
    rolling_validations = validate_rolling_windows(
        base,
        period,
        robust_symbols,
        universe,
        rolling_windows,
        args.top_widths,
        args.market_cache_dir,
        args.limit,
        target,
    )
    rolling_summary = summarize_rolling_validations(rolling_validations)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_walk_forward_pool_validation",
        "source": str(args.source),
        "period": period,
        "train_fraction": [0.0, 0.7],
        "test_fraction": [0.7, 1.0],
        "prototype_symbols": robust_symbols,
        "prototype": prototype,
        "rows": rows,
        "validations": validations,
        "best_validation": max(validations, key=lambda row: (bool(row["target_met"]), float(row["average_return"])), default=None),
        "rolling_windows": rolling_windows,
        "rolling_validations": rolling_validations,
        "rolling_summary": rolling_summary,
        "promotion_ready": any(bool(row["target_met"]) for row in validations) and bool(rolling_summary["promotion_ready"]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "top_symbols": [row["symbol"] for row in rows[:8]],
        "best_validation": _compact_validation(payload["best_validation"]),
        "rolling_summary": rolling_summary,
        "promotion_ready": payload["promotion_ready"],
    }, ensure_ascii=False))


def train_prototype(
    base: StrategyCandidate,
    period: str,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
) -> dict[str, float]:
    samples: list[dict[str, float]] = []
    for symbol in symbols:
        rows = _cache_loader(market_cache_dir, limit, (0.0, 0.7))(symbol, period)
        samples.extend(entry_feature_samples(base, rows))
    return average_features(samples)


def train_prototype_for_fraction(
    base: StrategyCandidate,
    period: str,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    fraction: tuple[float, float],
) -> dict[str, float]:
    samples: list[dict[str, float]] = []
    for symbol in symbols:
        rows = _cache_loader(market_cache_dir, limit, fraction)(symbol, period)
        samples.extend(entry_feature_samples(base, rows))
    return average_features(samples)


def rank_walk_forward_symbols(
    base: StrategyCandidate,
    period: str,
    prototype: dict[str, float],
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for symbol in symbols:
        train_rows = _cache_loader(market_cache_dir, limit, (0.0, 0.7))(symbol, period)
        samples = entry_feature_samples(base, train_rows)
        if not samples:
            continue
        features = average_features(samples)
        train_metrics = _validate_scenario(base, period, "train_70pct", [symbol], _cache_loader(market_cache_dir, limit, (0.0, 0.7)), target)
        shape = similarity_score(prototype, features)
        feedback = feedback_score(train_metrics, train_metrics)
        rows.append({
            "symbol": symbol,
            "combined_score": combined_score(shape, feedback),
            "similarity_score": shape,
            "train_feedback_score": feedback,
            "train": _compact_metrics(train_metrics),
            "entry_count": len(samples),
            "features": features,
        })
    rows.sort(key=lambda row: (float(row["combined_score"]), float(row["train_feedback_score"]), float(row["similarity_score"])), reverse=True)
    return rows


def rank_walk_forward_symbols_for_fraction(
    base: StrategyCandidate,
    period: str,
    prototype: dict[str, float],
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
    target: object,
    train_fraction: tuple[float, float],
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    loader = _cache_loader(market_cache_dir, limit, train_fraction)
    for symbol in symbols:
        train_rows = loader(symbol, period)
        samples = entry_feature_samples(base, train_rows)
        if not samples:
            continue
        features = average_features(samples)
        train_metrics = _validate_scenario(base, period, "train_window", [symbol], loader, target)
        shape = similarity_score(prototype, features)
        feedback = feedback_score(train_metrics, train_metrics)
        rows.append({
            "symbol": symbol,
            "combined_score": combined_score(shape, feedback),
            "similarity_score": shape,
            "train_feedback_score": feedback,
            "train": _compact_metrics(train_metrics),
            "entry_count": len(samples),
            "features": features,
        })
    rows.sort(key=lambda row: (float(row["combined_score"]), float(row["train_feedback_score"]), float(row["similarity_score"])), reverse=True)
    return rows


def validate_forward_widths(
    base: StrategyCandidate,
    period: str,
    rows: list[dict[str, object]],
    widths: list[int],
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> list[dict[str, object]]:
    validations: list[dict[str, object]] = []
    for width in widths:
        symbols = [str(row["symbol"]) for row in rows[:width]]
        if not symbols:
            continue
        candidate = StrategyCandidate(
            id=f"{base.id}_walk_forward_top{width}",
            description=f"{base.description} walk-forward top {width}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=base.periods,
            symbols=symbols,
            params=base.params,
        )
        result = validate_candidate(candidate, _fraction_loader(market_cache_dir, limit, (0.7, 1.0)), None)
        summary = _summary(
            result,
            candidate.params,
            target_return=target.target_return,
            target_win_rate=target.target_win_rate,
            min_closed_trades=target.min_closed_trades,
            max_holding_days=target.max_holding_days,
        )
        validations.append({
            **{key: value for key, value in summary.items() if key != "params"},
            "width": width,
            "symbols": symbols,
            "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
        })
    return validations


def validate_forward_widths_for_fraction(
    base: StrategyCandidate,
    period: str,
    rows: list[dict[str, object]],
    widths: list[int],
    market_cache_dir: Path,
    limit: int,
    target: object,
    test_fraction: tuple[float, float],
) -> list[dict[str, object]]:
    validations: list[dict[str, object]] = []
    for width in widths:
        symbols = [str(row["symbol"]) for row in rows[:width]]
        if not symbols:
            continue
        candidate = StrategyCandidate(
            id=f"{base.id}_walk_forward_{test_fraction[0]:.1f}_{test_fraction[1]:.1f}_top{width}",
            description=f"{base.description} walk-forward {test_fraction} top {width}",
            strategy=base.strategy,
            playbook=base.playbook,
            periods=base.periods,
            symbols=symbols,
            params=base.params,
        )
        result = validate_candidate(candidate, _fraction_loader(market_cache_dir, limit, test_fraction), None)
        summary = _summary(
            result,
            candidate.params,
            target_return=target.target_return,
            target_win_rate=target.target_win_rate,
            min_closed_trades=target.min_closed_trades,
            max_holding_days=target.max_holding_days,
        )
        validations.append({
            **{key: value for key, value in summary.items() if key != "params"},
            "width": width,
            "symbols": symbols,
            "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
        })
    return validations


def validate_rolling_windows(
    base: StrategyCandidate,
    period: str,
    prototype_symbols: list[str],
    universe: list[str],
    windows: list[dict[str, object]],
    widths: list[int],
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for window in windows:
        train_fraction = tuple(window["train_fraction"])  # type: ignore[arg-type]
        test_fraction = tuple(window["test_fraction"])  # type: ignore[arg-type]
        prototype = train_prototype_for_fraction(base, period, prototype_symbols, market_cache_dir, limit, train_fraction)  # type: ignore[arg-type]
        rows = rank_walk_forward_symbols_for_fraction(base, period, prototype, universe, market_cache_dir, limit, target, train_fraction)  # type: ignore[arg-type]
        validations = validate_forward_widths_for_fraction(base, period, rows, widths, market_cache_dir, limit, target, test_fraction)  # type: ignore[arg-type]
        best = max(validations, key=lambda row: (bool(row["target_met"]), float(row["average_return"])), default=None)
        results.append({
            "window": window,
            "top_symbols": [row["symbol"] for row in rows[:8]],
            "validations": validations,
            "best_validation": best,
        })
    return results


def parse_rolling_windows(values: list[str]) -> list[dict[str, object]]:
    windows: list[dict[str, object]] = []
    for value in values:
        parts = [float(part) for part in value.split(":")]
        if len(parts) != 4:
            raise ValueError(f"Invalid rolling window: {value}")
        train_start, train_end, test_start, test_end = parts
        if not 0 <= train_start < train_end <= test_start < test_end <= 1:
            raise ValueError(f"Invalid rolling window order: {value}")
        windows.append({
            "name": value,
            "train_fraction": [train_start, train_end],
            "test_fraction": [test_start, test_end],
        })
    return windows


def summarize_rolling_validations(results: list[dict[str, object]]) -> dict[str, object]:
    best_rows = [row["best_validation"] for row in results if row.get("best_validation")]
    if not best_rows:
        return {
            "window_count": len(results),
            "pass_count": 0,
            "average_return": 0.0,
            "average_closed_trades": 0.0,
            "promotion_ready": False,
        }
    return {
        "window_count": len(results),
        "pass_count": sum(1 for row in best_rows if bool(row["target_met"])),
        "average_return": round(sum(float(row["average_return"]) for row in best_rows) / len(best_rows), 4),
        "average_closed_trades": round(sum(float(row["closed_trades"]) for row in best_rows) / len(best_rows), 4),
        "promotion_ready": all(bool(row["target_met"]) for row in best_rows) and len(best_rows) == len(results),
    }


def _fraction_loader(market_cache_dir: Path, limit: int, fraction: tuple[float, float]):
    def load(symbol: str, period: str) -> list[dict[str, Any]]:
        return split_rows_by_fraction(_cache_loader(market_cache_dir, limit, None)(symbol, period), fraction)

    return load


def _compact_metrics(row: dict[str, object]) -> dict[str, object]:
    return {
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "max_drawdown": row["max_drawdown"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


def _compact_validation(row: dict[str, object] | None) -> dict[str, object] | None:
    if row is None:
        return None
    return {
        "width": row["width"],
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


if __name__ == "__main__":
    main()
