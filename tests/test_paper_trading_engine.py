from collections.abc import Sequence
from datetime import date

from packages.broker.paper import PaperBroker
from packages.broker.paper_engine import PaperTradingEngine
from packages.core.entities import Bar, OrderStatus, Signal, Side
from packages.risk.basic import BasicRiskManager
from packages.strategies.base import Strategy


class BuyOnceStrategy(Strategy):
    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        if history:
            return []
        return [Signal(bar.symbol, Side.BUY, 100, "first bar buy")]


def test_paper_engine_runs_signal_to_broker() -> None:
    bars = [Bar("000001.SZ", date(2026, 1, 1), 10, 10, 10, 10, 10000)]
    engine = PaperTradingEngine(BuyOnceStrategy(), broker=PaperBroker(initial_cash=10000))

    result = engine.run(bars)

    assert result.cash == 9000
    assert result.positions == {"000001.SZ": 100}
    assert result.orders[0].status == OrderStatus.FILLED


def test_paper_engine_applies_risk_before_broker() -> None:
    bars = [Bar("000001.SZ", date(2026, 1, 1), 10, 10, 10, 10, 10000)]
    broker = PaperBroker(initial_cash=10000)
    risk = BasicRiskManager(max_order_quantity=50)
    engine = PaperTradingEngine(BuyOnceStrategy(), broker=broker, risk=risk)

    result = engine.run(bars)

    assert result.cash == 10000
    assert result.positions == {}
    assert result.orders == []
