from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from packages.backtest.signal_performance import evaluate_signal_performance
from packages.strategies.ma_reversion_w_macd import ma_reversion_w_macd_signals
from packages.strategies.main_wave_trend_v2 import main_wave_trend_v2_signals
from packages.strategies.main_wave_trend_v3 import main_wave_trend_v3_signals


@dataclass(frozen=True)
class StrategyCandidate:
    id: str
    description: str
    strategy: str
    periods: list[str]
    symbols: list[str]
    params: dict[str, Any]


def validate_candidate(
    candidate: StrategyCandidate,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    for period in candidate.periods:
        for symbol in candidate.symbols:
            metrics = evaluate_candidate_case(candidate, symbol, period, load_bars(symbol, period))
            rows.append(metrics)
    average_score = round(sum(float(row["score"]) for row in rows) / max(len(rows), 1), 4)
    return {
        "candidate_id": candidate.id,
        "description": candidate.description,
        "strategy": candidate.strategy,
        "average_score": average_score,
        "cases": rows,
    }


def evaluate_candidate_case(
    candidate: StrategyCandidate,
    symbol: str,
    period: str,
    bars: list[dict[str, Any]],
) -> dict[str, object]:
    signals = _run_strategy(candidate.strategy, bars, {**candidate.params, **_period_params(period)})
    metrics = evaluate_signal_performance([_format_signal(signal, candidate.strategy) for signal in signals])
    score = strategy_score(metrics, period=period, strategy=candidate.strategy)
    return {
        "symbol": symbol,
        "period": period,
        "strategy": candidate.strategy,
        "score": score,
        "signal_count": len(signals),
        "closed_trades": metrics["closed_trades"],
        "win_rate": metrics["win_rate"],
        "average_return": metrics["average_return"],
        "profit_factor": metrics["profit_factor"],
        "max_drawdown": metrics["max_drawdown"],
        "average_holding_days": metrics["average_holding_days"],
        "qualified": is_qualified(metrics, period),
    }


def strategy_score(metrics: dict[str, object], *, period: str, strategy: str) -> float:
    closed = int(metrics.get("closed_trades") or 0)
    average_return = float(metrics.get("average_return") or 0)
    profit_factor = float(metrics.get("profit_factor") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    max_drawdown = float(metrics.get("max_drawdown") or 0)
    holding_days = float(metrics.get("average_holding_days") or 0)
    min_trades = _min_trades(period)
    sample_penalty = max(min_trades - closed, 0) * 3.5
    holding_penalty = max(holding_days - _target_holding_days(period), 0.0) * _holding_penalty(period)
    dead_penalty = 25.0 if closed == 0 else 0.0
    return round(
        average_return * 100
        + profit_factor * 2
        + win_rate * 3
        - max_drawdown * 12
        - holding_penalty
        - sample_penalty
        - dead_penalty,
        4,
    )


def is_qualified(metrics: dict[str, object], period: str) -> bool:
    return (
        int(metrics.get("closed_trades") or 0) >= _min_trades(period)
        and float(metrics.get("average_return") or 0) > 0
        and float(metrics.get("max_drawdown") or 0) <= _max_drawdown(period)
        and float(metrics.get("average_holding_days") or 0) <= _target_holding_days(period)
    )


def _run_strategy(strategy: str, bars: list[dict[str, Any]], params: dict[str, Any]) -> list[object]:
    if strategy == "main_wave_trend_v2":
        return list(main_wave_trend_v2_signals(bars, **params))
    if strategy == "main_wave_trend_v3":
        return list(main_wave_trend_v3_signals(bars, **params))
    if strategy == "ma_reversion_w_macd":
        allowed = {key: value for key, value in params.items() if key in {"quantity"}}
        return list(ma_reversion_w_macd_signals(bars, **allowed))
    raise ValueError(f"unsupported strategy: {strategy}")


def _format_signal(signal: object, strategy: str) -> dict[str, object]:
    return {
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": strategy,
    }


def _period_params(period: str) -> dict[str, object]:
    if period == "30m":
        return {"max_holding_days": 3.0}
    if period == "60m":
        return {"max_holding_days": 6.0}
    return {}


def _target_holding_days(period: str) -> float:
    return {"30m": 3.0, "60m": 6.0, "day": 15.0}.get(period, 10.0)


def _holding_penalty(period: str) -> float:
    return {"30m": 2.0, "60m": 1.2, "day": 0.45}.get(period, 1.0)


def _min_trades(period: str) -> int:
    return {"30m": 8, "60m": 4, "day": 8}.get(period, 6)


def _max_drawdown(period: str) -> float:
    return {"30m": 0.08, "60m": 0.12, "day": 0.2}.get(period, 0.15)
