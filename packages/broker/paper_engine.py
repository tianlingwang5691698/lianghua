from dataclasses import dataclass, field

from packages.broker.paper import PaperBroker
from packages.core.entities import Bar, BrokerOrderResult, Order
from packages.risk.basic import BasicRiskManager
from packages.strategies.base import Strategy


@dataclass
class PaperTradingResult:
    cash: float
    positions: dict[str, int] = field(default_factory=dict)
    orders: list[BrokerOrderResult] = field(default_factory=list)


class PaperTradingEngine:
    def __init__(
        self,
        strategy: Strategy,
        broker: PaperBroker | None = None,
        risk: BasicRiskManager | None = None,
    ) -> None:
        self.strategy = strategy
        self.broker = broker or PaperBroker()
        self.risk = risk or BasicRiskManager()
        self.history: list[Bar] = []

    def on_bar(self, bar: Bar) -> list[BrokerOrderResult]:
        results: list[BrokerOrderResult] = []
        for signal in self.strategy.on_bar(bar, self.history):
            order = Order(signal.symbol, signal.side, signal.quantity, bar.close)
            if not self.risk.approve(order):
                continue
            results.append(self.broker.place_order(order))
        self.history.append(bar)
        return results

    def run(self, bars: list[Bar]) -> PaperTradingResult:
        orders: list[BrokerOrderResult] = []
        for bar in bars:
            orders.extend(self.on_bar(bar))
        return PaperTradingResult(
            cash=self.broker.cash,
            positions={symbol: position.quantity for symbol, position in self.broker.positions.items()},
            orders=orders,
        )
