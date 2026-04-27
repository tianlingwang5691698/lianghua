from dataclasses import dataclass, field

from packages.core.entities import Bar, Order, Position, Side
from packages.risk.basic import BasicRiskManager
from packages.strategies.base import Strategy


@dataclass
class BacktestResult:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)
    orders: list[Order] = field(default_factory=list)


class BacktestEngine:
    def __init__(self, strategy: Strategy, initial_cash: float = 100000.0) -> None:
        self.strategy = strategy
        self.initial_cash = initial_cash
        self.risk = BasicRiskManager()

    def run(self, bars: list[Bar]) -> BacktestResult:
        cash = self.initial_cash
        positions: dict[str, Position] = {}
        orders: list[Order] = []
        history: list[Bar] = []

        for bar in bars:
            for signal in self.strategy.on_bar(bar, history):
                order = Order(signal.symbol, signal.side, signal.quantity, bar.close)
                if not self.risk.approve(order):
                    continue

                amount = order.quantity * bar.close
                position = positions.setdefault(order.symbol, Position(order.symbol))

                if order.side == Side.BUY and cash >= amount:
                    total_cost = position.avg_cost * position.quantity + amount
                    position.quantity += order.quantity
                    position.avg_cost = total_cost / position.quantity
                    cash -= amount
                    orders.append(order)

                if order.side == Side.SELL and position.quantity >= order.quantity:
                    position.quantity -= order.quantity
                    cash += amount
                    orders.append(order)

            history.append(bar)

        return BacktestResult(cash=cash, positions=positions, orders=orders)
