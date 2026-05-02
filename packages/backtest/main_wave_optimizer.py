from __future__ import annotations

from typing import Any

from packages.backtest.signal_performance import evaluate_signal_performance
from packages.strategies.main_wave_trend import main_wave_trend_signals


def optimize_main_wave_trend(rows: list[dict[str, Any]], *, min_closed_trades: int = 10) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    for breakout_lookback in (10, 20, 40, 60):
        for volume_multiplier in (1.0, 1.2, 1.5, 2.0):
            for exit_mode in ("any", "ma13_macd", "ma7_cross", "ma77"):
                for stop_loss_pct in (0.0, 0.05, 0.08, 0.1):
                    signals = main_wave_trend_signals(
                        rows,
                        breakout_lookback=breakout_lookback,
                        volume_multiplier=volume_multiplier,
                        exit_mode=exit_mode,
                        stop_loss_pct=stop_loss_pct,
                    )
                    signal_rows = [_format_signal(signal) for signal in signals]
                    metrics = evaluate_signal_performance(signal_rows)
                    closed = int(metrics["closed_trades"])
                    average_return = float(metrics["average_return"])
                    max_drawdown = float(metrics["max_drawdown"])
                    score = average_return * max(closed, 1) - max_drawdown
                    eligible = closed >= min_closed_trades
                    candidate = eligible and average_return > 0 and max_drawdown <= 0.2
                    results.append({
                        "breakout_lookback": breakout_lookback,
                        "volume_multiplier": volume_multiplier,
                        "exit_mode": exit_mode,
                        "stop_loss_pct": stop_loss_pct,
                        "signal_count": len(signal_rows),
                        "closed_trades": closed,
                        "eligible": eligible,
                        "candidate": candidate,
                        "win_rate": metrics["win_rate"],
                        "average_return": average_return,
                        "profit_factor": metrics["profit_factor"],
                        "max_drawdown": max_drawdown,
                        "score": score,
                    })
    return sorted(results, key=lambda row: float(row["score"]), reverse=True)


def _format_signal(signal: object) -> dict[str, object]:
    return {
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": "main_wave_trend",
    }
