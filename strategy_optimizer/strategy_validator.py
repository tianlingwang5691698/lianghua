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
    playbook: str
    periods: list[str]
    symbols: list[str]
    params: dict[str, Any]


def validate_candidate(
    candidate: StrategyCandidate,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
    research_provider: Callable[[StrategyCandidate, str, str, dict[str, object]], dict[str, object]] | None = None,
) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    for period in candidate.periods:
        for symbol in candidate.symbols:
            metrics = evaluate_candidate_case(candidate, symbol, period, load_bars(symbol, period), research_provider)
            rows.append(metrics)
    average_score = round(sum(float(row["score"]) for row in rows) / max(len(rows), 1), 4)
    return {
        "candidate_id": candidate.id,
        "description": candidate.description,
        "strategy": candidate.strategy,
        "playbook": candidate.playbook,
        "average_score": average_score,
        "qualified_cases": sum(1 for row in rows if bool(row["qualified"])),
        "case_count": len(rows),
        "cases": rows,
    }


def evaluate_candidate_case(
    candidate: StrategyCandidate,
    symbol: str,
    period: str,
    bars: list[dict[str, Any]],
    research_provider: Callable[[StrategyCandidate, str, str, dict[str, object]], dict[str, object]] | None = None,
) -> dict[str, object]:
    signals = _run_strategy(candidate.strategy, bars, {**candidate.params, **_period_params(period)})
    metrics = evaluate_signal_performance([_format_signal(signal, candidate.strategy) for signal in signals])
    technical_score = strategy_score(metrics, period=period, playbook=candidate.playbook)
    research = research_provider(candidate, symbol, period, metrics) if research_provider else _neutral_research_score()
    research_score = float(research.get("research_score", 50))
    research_bonus = round((research_score - 50.0) * 0.08, 4)
    score = round(technical_score + research_bonus, 4)
    return {
        "symbol": symbol,
        "period": period,
        "strategy": candidate.strategy,
        "playbook": candidate.playbook,
        "score": score,
        "technical_score": technical_score,
        "research_score": round(research_score, 1),
        "research_bonus": research_bonus,
        "research_rating": str(research.get("rating", "中性")),
        "research_components": research.get("components", {}),
        "signal_count": len(signals),
        "closed_trades": metrics["closed_trades"],
        "win_rate": metrics["win_rate"],
        "average_return": metrics["average_return"],
        "profit_factor": metrics["profit_factor"],
        "max_drawdown": metrics["max_drawdown"],
        "average_holding_days": metrics["average_holding_days"],
        "qualified": is_qualified(metrics, period, candidate.playbook),
    }


def strategy_score(metrics: dict[str, object], *, period: str, playbook: str = "") -> float:
    closed = int(metrics.get("closed_trades") or 0)
    average_return = float(metrics.get("average_return") or 0)
    profit_factor = float(metrics.get("profit_factor") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    max_drawdown = float(metrics.get("max_drawdown") or 0)
    holding_days = float(metrics.get("average_holding_days") or 0)
    rule = _playbook_rule(period, playbook)
    min_trades = int(rule["min_trades"])
    sample_penalty = max(min_trades - closed, 0) * float(rule["sample_penalty"])
    holding_penalty = max(holding_days - float(rule["target_holding_days"]), 0.0) * float(rule["holding_penalty"])
    negative_return_penalty = 8.0 if average_return <= 0 else 0.0
    dead_penalty = 25.0 if closed == 0 else 0.0
    return round(
        average_return * float(rule["return_weight"])
        + profit_factor * float(rule["profit_factor_weight"])
        + win_rate * float(rule["win_rate_weight"])
        - max_drawdown * float(rule["drawdown_weight"])
        - holding_penalty
        - sample_penalty
        - negative_return_penalty
        - dead_penalty,
        4,
    )


def is_qualified(metrics: dict[str, object], period: str, playbook: str = "") -> bool:
    rule = _playbook_rule(period, playbook)
    return (
        int(metrics.get("closed_trades") or 0) >= int(rule["min_trades"])
        and float(metrics.get("average_return") or 0) > 0
        and float(metrics.get("max_drawdown") or 0) <= float(rule["max_drawdown"])
        and float(metrics.get("average_holding_days") or 0) <= float(rule["target_holding_days"])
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


def _playbook_rule(period: str, playbook: str) -> dict[str, float]:
    if playbook == "intraday_quick":
        return {
            "target_holding_days": {"30m": 3.0, "60m": 6.0}.get(period, 3.0),
            "min_trades": {"30m": 8, "60m": 4}.get(period, 6),
            "max_drawdown": {"30m": 0.08, "60m": 0.12}.get(period, 0.1),
            "return_weight": 130.0,
            "profit_factor_weight": 2.2,
            "win_rate_weight": 3.2,
            "drawdown_weight": 13.0,
            "holding_penalty": {"30m": 2.0, "60m": 1.2}.get(period, 1.5),
            "sample_penalty": 3.5,
        }
    if playbook == "rebound":
        return {
            "target_holding_days": {"30m": 4.0, "60m": 8.0, "day": 20.0}.get(period, 10.0),
            "min_trades": {"30m": 8, "60m": 5, "day": 6}.get(period, 6),
            "max_drawdown": {"30m": 0.1, "60m": 0.14, "day": 0.22}.get(period, 0.15),
            "return_weight": 100.0,
            "profit_factor_weight": 2.0,
            "win_rate_weight": 3.8,
            "drawdown_weight": 12.0,
            "holding_penalty": 0.8,
            "sample_penalty": 3.0,
        }
    return {
        "target_holding_days": {"day": 15.0, "60m": 6.0, "30m": 3.0}.get(period, 10.0),
        "min_trades": {"day": 8, "60m": 4, "30m": 8}.get(period, 6),
        "max_drawdown": {"day": 0.2, "60m": 0.12, "30m": 0.08}.get(period, 0.15),
        "return_weight": 100.0,
        "profit_factor_weight": 2.0,
        "win_rate_weight": 3.0,
        "drawdown_weight": 12.0,
        "holding_penalty": {"day": 0.45, "60m": 1.2, "30m": 2.0}.get(period, 1.0),
        "sample_penalty": 3.5,
    }


def _neutral_research_score() -> dict[str, object]:
    return {
        "research_score": 50.0,
        "rating": "中性",
        "components": {"tech": 50.0, "sector": 50.0, "news": 50.0, "notice": 50.0, "value": 50.0, "risk": 50.0},
    }
