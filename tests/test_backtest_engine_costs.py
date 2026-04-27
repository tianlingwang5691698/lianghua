from collections.abc import Sequence
from datetime import date

from packages.backtest.costs import CostModel
from packages.backtest.engine import BacktestEngine
from packages.core.entities import Bar, Signal, Side
from packages.strategies.base import Strategy


class BuyOnceStrategy(Strategy):
    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        if history:
            return []
        return [Signal(bar.symbol, Side.BUY, 100, "first bar buy")]


def test_backtest_cash_includes_costs() -> None:
    bars = [Bar("000001.SZ", date(2026, 1, 1), 10, 11, 9, 10, 10000)]
    cost_model = CostModel(commission_rate=0, min_commission=5, slippage_rate=0)

    result = BacktestEngine(BuyOnceStrategy(), initial_cash=10000, cost_model=cost_model).run(bars)

    assert result.cash == 8995
