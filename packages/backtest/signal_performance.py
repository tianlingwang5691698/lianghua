from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SignalTrade:
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    return_rate: float
    holding_signals: int
    entry_reason: str
    exit_reason: str


def evaluate_signal_performance(signals: list[dict[str, Any]]) -> dict[str, object]:
    open_buy: tuple[int, dict[str, Any]] | None = None
    trades: list[SignalTrade] = []
    ignored_sells = 0

    for index, signal in enumerate(signals):
        side = str(signal.get("side", "")).lower()
        if side == "buy" and open_buy is None:
            open_buy = (index, signal)
            continue
        if side == "sell":
            if open_buy is None:
                ignored_sells += 1
                continue
            entry_index, entry = open_buy
            entry_price = float(entry["price"])
            exit_price = float(signal["price"])
            trades.append(
                SignalTrade(
                    entry_time=str(entry["time"]),
                    exit_time=str(signal["time"]),
                    entry_price=entry_price,
                    exit_price=exit_price,
                    return_rate=(exit_price - entry_price) / entry_price if entry_price else 0.0,
                    holding_signals=index - entry_index,
                    entry_reason=str(entry.get("reason", "")),
                    exit_reason=str(signal.get("reason", "")),
                )
            )
            open_buy = None

    returns = [trade.return_rate for trade in trades]
    wins = [value for value in returns if value > 0]
    losses = [value for value in returns if value <= 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    equity = 1.0
    peak = 1.0
    max_drawdown = 0.0
    equity_curve: list[dict[str, object]] = []
    for trade, value in zip(trades, returns):
        equity *= 1 + value
        peak = max(peak, equity)
        drawdown = (peak - equity) / peak if peak else 0.0
        max_drawdown = max(max_drawdown, drawdown)
        equity_curve.append({
            "time": trade.exit_time,
            "equity": equity,
            "drawdown": drawdown,
            "return_rate": value,
        })

    closed = len(trades)
    return {
        "closed_trades": closed,
        "open_trades": 1 if open_buy else 0,
        "ignored_sells": ignored_sells,
        "win_rate": len(wins) / closed if closed else 0.0,
        "average_return": sum(returns) / closed if closed else 0.0,
        "average_win": sum(wins) / len(wins) if wins else 0.0,
        "average_loss": sum(losses) / len(losses) if losses else 0.0,
        "profit_factor": gross_profit / gross_loss if gross_loss else (gross_profit if gross_profit else 0.0),
        "max_drawdown": max_drawdown,
        "average_holding_signals": sum(trade.holding_signals for trade in trades) / closed if closed else 0.0,
        "equity_curve": equity_curve,
        "trades": [trade.__dict__ for trade in trades],
    }
