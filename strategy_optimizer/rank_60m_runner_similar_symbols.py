from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from packages.backtest.signal_performance import evaluate_signal_performance
from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, _format_signal, _run_strategy, validate_candidate
from strategy_optimizer.validate_60m_fit_runner_oos import _cache_loader, _validate_scenario
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


DEFAULT_ROBUST_ARTIFACT = DEFAULT_ARTIFACTS_DIR / "60m_runner_robust_symbols.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank symbols by similarity to robust 60m runner entry features.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--robust-artifact", type=Path, default=DEFAULT_ROBUST_ARTIFACT)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--top-widths", nargs="*", type=int, default=[3, 5, 8, 12])
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_runner_similar_symbols.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    robust_artifact = json.loads(args.robust_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    robust_symbols = [str(symbol) for symbol in robust_artifact.get("robust_symbols", [])]
    prototype = prototype_features(base, period, robust_symbols, args.market_cache_dir, args.limit)
    target = _target_for_period(period)
    rows = rank_similar_symbols(
        base,
        period,
        prototype,
        [symbol for symbol in research_symbols(args.themes) if not _is_market_index(symbol)],
        args.market_cache_dir,
        args.limit,
        target,
    )
    validations = validate_top_widths(base, period, rows, args.top_widths, args.market_cache_dir, args.limit)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_runner_similarity_rank",
        "source": str(args.source),
        "robust_artifact": str(args.robust_artifact),
        "period": period,
        "robust_symbols": robust_symbols,
        "prototype": prototype,
        "rows": rows,
        "validations": validations,
        "best_validation": max(validations, key=lambda row: (bool(row["target_met"]), float(row["average_return"])), default=None),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "robust_symbols": robust_symbols,
        "top_symbols": [row["symbol"] for row in rows[:8]],
        "best_validation": _compact_validation(payload["best_validation"]),
    }, ensure_ascii=False))


def prototype_features(
    base: StrategyCandidate,
    period: str,
    symbols: list[str],
    market_cache_dir: Path,
    limit: int,
) -> dict[str, float]:
    samples: list[dict[str, float]] = []
    for symbol in symbols:
        rows = _cache_loader(market_cache_dir, limit, None)(symbol, period)
        samples.extend(entry_feature_samples(base, rows))
    return average_features(samples)


def rank_similar_symbols(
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
        bars = _cache_loader(market_cache_dir, limit, None)(symbol, period)
        samples = entry_feature_samples(base, bars)
        if not samples:
            continue
        avg = average_features(samples)
        full = _validate_scenario(base, period, "full", [symbol], _cache_loader(market_cache_dir, limit, None), target)
        oos = _validate_scenario(base, period, "last_30pct_oos", [symbol], _cache_loader(market_cache_dir, limit, (0.7, 1.0)), target)
        shape = similarity_score(prototype, avg)
        feedback = feedback_score(full, oos)
        rows.append({
            "symbol": symbol,
            "similarity_score": shape,
            "feedback_score": feedback,
            "combined_score": combined_score(shape, feedback),
            "entry_count": len(samples),
            "full": _compact_metrics(full),
            "last_30pct_oos": _compact_metrics(oos),
            "features": avg,
        })
    rows.sort(key=lambda row: (float(row["combined_score"]), float(row["feedback_score"]), float(row["similarity_score"])), reverse=True)
    return rows


def entry_feature_samples(base: StrategyCandidate, bars: list[dict[str, Any]]) -> list[dict[str, float]]:
    raw_signals = [_format_signal(signal, base.strategy) for signal in _run_strategy(base.strategy, bars, base.params)]
    metrics = evaluate_signal_performance(raw_signals)
    times = {str(trade["entry_time"]) for trade in metrics["trades"]}
    by_time = {str(row.get("trade_date") or row.get("time") or ""): index for index, row in enumerate(bars)}
    return [entry_features(bars, by_time[time]) for time in times if time in by_time]


def entry_features(bars: list[dict[str, Any]], index: int) -> dict[str, float]:
    closes = [_num(row.get("close")) for row in bars]
    highs = [_num(row.get("high")) for row in bars]
    lows = [_num(row.get("low")) for row in bars]
    volumes = [_num(row.get("volume")) for row in bars]
    close = closes[index]
    high = highs[index]
    low = lows[index]
    ma7 = _sma_at(closes, index, 7)
    ma13 = _sma_at(closes, index, 13)
    ma34 = _sma_at(closes, index, 34)
    volume_ma20 = _sma_at(volumes, index, 20)
    hist = _macd_hist(closes)
    compression_lows = lows[max(0, index - 3): index + 1]
    compression_highs = highs[max(0, index - 3): index + 1]
    recent_high = max(highs[max(0, index - 20): index + 1], default=high)
    return {
        "volume_ratio": volumes[index] / volume_ma20 if volume_ma20 else 0.0,
        "ma7_ma13": ma7 / ma13 - 1 if ma7 and ma13 else 0.0,
        "ma13_ma34": ma13 / ma34 - 1 if ma13 and ma34 else 0.0,
        "ma13_slope3": _slope(closes, index, 13, 3),
        "ma34_slope5": _slope(closes, index, 34, 5),
        "macd_hist_pct": hist[index] / close if close and index < len(hist) else 0.0,
        "close_position": (close - low) / (high - low) if high > low else 0.0,
        "compression_pct": (max(compression_highs) - min(compression_lows)) / close if close and compression_lows and compression_highs else 0.0,
        "near_high_pct": close / recent_high - 1 if recent_high else 0.0,
    }


def average_features(samples: list[dict[str, float]]) -> dict[str, float]:
    if not samples:
        return {}
    keys = sorted({key for sample in samples for key in sample})
    return {key: round(sum(sample.get(key, 0.0) for sample in samples) / len(samples), 6) for key in keys}


def similarity_score(prototype: dict[str, float], features: dict[str, float]) -> float:
    if not prototype or not features:
        return 0.0
    weights = {
        "volume_ratio": 0.5,
        "ma7_ma13": 8.0,
        "ma13_ma34": 6.0,
        "ma13_slope3": 10.0,
        "ma34_slope5": 10.0,
        "macd_hist_pct": 80.0,
        "close_position": 1.0,
        "compression_pct": 3.0,
        "near_high_pct": 5.0,
    }
    distance = 0.0
    for key, weight in weights.items():
        distance += abs(features.get(key, 0.0) - prototype.get(key, 0.0)) * weight
    return round(max(0.0, 100.0 - distance * 100.0), 4)


def feedback_score(full: dict[str, object], oos: dict[str, object]) -> float:
    full_score = _return_score(full, return_weight=420.0, trade_cap=6.0)
    oos_score = _return_score(oos, return_weight=650.0, trade_cap=3.0)
    if float(oos.get("closed_trades") or 0) <= 0:
        oos_score -= 20.0
    return round(max(0.0, min(100.0, full_score * 0.45 + oos_score * 0.55)), 4)


def combined_score(shape_score: float, return_feedback_score: float) -> float:
    return round(shape_score * 0.35 + return_feedback_score * 0.65, 4)


def _return_score(metrics: dict[str, object], *, return_weight: float, trade_cap: float) -> float:
    avg_return = float(metrics.get("average_return") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    trades = float(metrics.get("closed_trades") or 0)
    drawdown = float(metrics.get("max_drawdown") or 0)
    holding_days = float(metrics.get("average_holding_days") or 0)
    return (
        avg_return * return_weight
        + win_rate * 18.0
        + min(trades, trade_cap) * 5.0
        - drawdown * 220.0
        - max(holding_days - 6.0, 0.0) * 4.0
    )


def validate_top_widths(
    base: StrategyCandidate,
    period: str,
    rows: list[dict[str, object]],
    widths: list[int],
    market_cache_dir: Path,
    limit: int,
) -> list[dict[str, object]]:
    target = _target_for_period(period)
    validations: list[dict[str, object]] = []
    for width in widths:
        symbols = [str(row["symbol"]) for row in rows[:width]]
        if not symbols:
            continue
        candidate = StrategyCandidate(
            id=f"{base.id}_similar_top{width}",
            description=f"{base.description} similarity top {width}",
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
        validations.append({
            **{key: value for key, value in summary.items() if key != "params"},
            "width": width,
            "symbols": symbols,
            "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
        })
    return validations


def _compact_validation(row: dict[str, object] | None) -> dict[str, object] | None:
    if row is None:
        return None
    return {
        "width": row["width"],
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "target_met": row["target_met"],
    }


def _compact_metrics(row: dict[str, object]) -> dict[str, object]:
    return {
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "max_drawdown": row["max_drawdown"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


def _sma_at(values: list[float], index: int, window: int) -> float:
    if index + 1 < window:
        return 0.0
    subset = values[index - window + 1: index + 1]
    return sum(subset) / window


def _slope(values: list[float], index: int, window: int, span: int) -> float:
    current = _sma_at(values, index, window)
    previous = _sma_at(values, index - span, window) if index - span >= 0 else 0.0
    return current / previous - 1 if current and previous else 0.0


def _macd_hist(values: list[float]) -> list[float]:
    ema12 = _ema(values, 12)
    ema26 = _ema(values, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = _ema(dif, 9)
    return [(d - e) * 2 for d, e in zip(dif, dea)]


def _ema(values: list[float], span: int) -> list[float]:
    if not values:
        return []
    alpha = 2 / (span + 1)
    output = [values[0]]
    for value in values[1:]:
        output.append(value * alpha + output[-1] * (1 - alpha))
    return output


def _num(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
