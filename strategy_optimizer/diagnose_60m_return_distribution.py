from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from packages.backtest.signal_performance import evaluate_signal_performance
from strategy_optimizer.optimize_60m_return import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.optimize_60m_return import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import _apply_entry_filters
from strategy_optimizer.strategy_validator import _format_signal
from strategy_optimizer.strategy_validator import _run_strategy


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose 60m trade return distribution from optimizer best row.")
    parser.add_argument("--optimizer-artifact", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_return_optimizer.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_return_distribution.json")
    args = parser.parse_args()

    artifact = json.loads(args.optimizer_artifact.read_text(encoding="utf-8"))
    candidate, period = candidate_from_optimizer_artifact(artifact)
    rows = diagnose_candidate(candidate, args.market_cache_dir, period)
    payload = {
        "source_optimizer": str(args.optimizer_artifact),
        "candidate_id": candidate.id,
        "strategy": candidate.strategy,
        "period": period,
        "symbols": candidate.symbols,
        "diagnosis": summarize_trade_paths(rows),
        "trades": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "output": str(args.output), **payload["diagnosis"]}, ensure_ascii=False))


def candidate_from_optimizer_artifact(artifact: dict[str, Any]) -> tuple[StrategyCandidate, str]:
    best = artifact["best"]
    period = str(artifact.get("period") or best.get("period") or "60m")
    symbols = artifact.get("symbols") or artifact.get("focus_symbols") or []
    return (
        StrategyCandidate(
            id=str(best["candidate_id"]),
            description=str(best["description"]),
            strategy=str(best["strategy"]),
            playbook=str(best["playbook"]),
            periods=[period],
            symbols=[str(symbol) for symbol in symbols],
            params=dict(best["params"]),
        ),
        period,
    )


def diagnose_candidate(candidate: StrategyCandidate, market_cache_dir: Path, period: str) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    context_bars = _load_cache_rows(market_cache_dir, "000001.SH", period)
    for symbol in candidate.symbols:
        bars = _load_cache_rows(market_cache_dir, symbol, period)
        if not bars:
            continue
        raw_signals = [_format_signal(signal, candidate.strategy) for signal in _run_strategy(candidate.strategy, bars, candidate.params)]
        filtered = _apply_entry_filters(raw_signals, bars, candidate.params.get("entry_filters", {}), context_bars)
        metrics = evaluate_signal_performance(filtered["signals"])
        for trade in metrics["trades"]:
            output.append(_trade_path(symbol, trade, bars))
    return output


def summarize_trade_paths(rows: list[dict[str, object]]) -> dict[str, object]:
    returns = [float(row["return_rate"]) for row in rows]
    mfes = [float(row["max_favorable_return"]) for row in rows]
    maes = [float(row["max_adverse_return"]) for row in rows]
    efficiencies = [float(row["exit_efficiency"]) for row in rows if float(row["max_favorable_return"]) > 0]
    exit_reasons = Counter(str(row["exit_reason"]) for row in rows)
    no_follow_through = sum(1 for row in rows if float(row["max_favorable_return"]) < 0.03)
    gave_back = sum(1 for row in rows if float(row["max_favorable_return"]) >= 0.05 and float(row["exit_efficiency"]) < 0.45)
    deep_adverse = sum(1 for row in rows if float(row["max_adverse_return"]) <= -0.025)
    diagnosis = _diagnosis_label(mfes, efficiencies, no_follow_through, deep_adverse, len(rows))
    return {
        "trade_count": len(rows),
        "win_rate": round(sum(1 for value in returns if value > 0) / len(returns), 4) if returns else 0.0,
        "average_return": _avg(returns),
        "median_return": round(median(returns), 4) if returns else 0.0,
        "average_mfe": _avg(mfes),
        "average_mae": _avg(maes),
        "average_exit_efficiency": _avg(efficiencies),
        "no_follow_through_count": no_follow_through,
        "giveback_count": gave_back,
        "deep_adverse_count": deep_adverse,
        "exit_reasons": dict(exit_reasons.most_common()),
        "primary_diagnosis": diagnosis,
    }


def _trade_path(symbol: str, trade: dict[str, object], bars: list[dict[str, Any]]) -> dict[str, object]:
    entry_time = str(trade["entry_time"])
    exit_time = str(trade["exit_time"])
    entry_index = _time_index(bars, entry_time)
    exit_index = _time_index(bars, exit_time)
    entry_price = float(trade["entry_price"])
    window = bars[entry_index:exit_index + 1] if entry_index >= 0 and exit_index >= entry_index else []
    highs = [_float(row.get("high")) for row in window]
    lows = [_float(row.get("low")) for row in window]
    mfe = max((high / entry_price - 1 for high in highs if entry_price), default=0.0)
    mae = min((low / entry_price - 1 for low in lows if entry_price), default=0.0)
    return_rate = float(trade["return_rate"])
    efficiency = return_rate / mfe if mfe > 0 else 0.0
    return {
        "symbol": symbol,
        "entry_time": entry_time,
        "exit_time": exit_time,
        "return_rate": round(return_rate, 4),
        "holding_days": round(float(trade["holding_days"]), 4),
        "max_favorable_return": round(mfe, 4),
        "max_adverse_return": round(mae, 4),
        "exit_efficiency": round(efficiency, 4),
        "exit_reason": str(trade["exit_reason"]),
    }


def _diagnosis_label(mfes: list[float], efficiencies: list[float], no_follow_through: int, deep_adverse: int, trade_count: int) -> str:
    avg_mfe = _avg(mfes)
    avg_efficiency = _avg(efficiencies)
    if trade_count == 0:
        return "no_trades"
    if no_follow_through / trade_count >= 0.45 and deep_adverse / trade_count >= 0.45:
        return "entry_has_weak_follow_through_and_high_adverse_excursion"
    if avg_mfe < 0.03:
        return "entry_has_weak_follow_through"
    if avg_efficiency < 0.45:
        return "exit_gives_back_too_much_profit"
    if deep_adverse / trade_count >= 0.45:
        return "entry_suffers_too_much_adverse_excursion"
    return "edge_is_small_but_balanced"


def _load_cache_rows(market_cache_dir: Path, symbol: str, period: str) -> list[dict[str, Any]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def _time_index(rows: list[dict[str, Any]], value: str) -> int:
    for index, row in enumerate(rows):
        if str(row.get("trade_date") or row.get("time") or "") == value:
            return index
    return -1


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def _float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
