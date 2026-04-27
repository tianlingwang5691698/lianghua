from datetime import date
from collections.abc import Sequence

from packages.backtest.engine import BacktestEngine
from packages.core.entities import Bar, Signal, Side
from packages.strategies.base import Strategy


class BuyOnceStrategy(Strategy):
    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        if history:
            return []
        return [Signal(bar.symbol, Side.BUY, 100, "first bar buy")]


def test_backtest_buys_once() -> None:
    bars = [Bar("000001.SZ", date(2026, 1, 1), 10, 11, 9, 10, 10000)]

    result = BacktestEngine(BuyOnceStrategy(), initial_cash=10000).run(bars)

    assert result.cash == 9000
    assert result.positions["000001.SZ"].quantity == 100
    assert len(result.orders) == 1
