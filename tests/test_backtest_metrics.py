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


def test_backtest_result_metrics() -> None:
    bars = [
        Bar("000001.SZ", date(2026, 1, 1), 10, 10, 10, 10, 10000),
        Bar("000001.SZ", date(2026, 1, 2), 12, 12, 12, 12, 10000),
    ]
    zero_cost = CostModel(commission_rate=0, min_commission=0, sell_stamp_tax_rate=0, slippage_rate=0)

    result = BacktestEngine(BuyOnceStrategy(), initial_cash=10000, cost_model=zero_cost).run(bars)

    assert result.market_value == 1200
    assert result.total_assets == 10200
    assert result.return_rate == 0.02
