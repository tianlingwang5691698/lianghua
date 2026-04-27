from dataclasses import dataclass, field

from packages.backtest.costs import CostModel
from packages.core.entities import Bar, Order, Position, Side
from packages.risk.basic import BasicRiskManager
from packages.strategies.base import Strategy


@dataclass
class BacktestResult:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)
    orders: list[Order] = field(default_factory=list)


class BacktestEngine:
    def __init__(
        self,
        strategy: Strategy,
        initial_cash: float = 100000.0,
        cost_model: CostModel | None = None,
    ) -> None:
        self.strategy = strategy
        self.initial_cash = initial_cash
        self.cost_model = cost_model or CostModel()
        self.risk = BasicRiskManager()

    def run(self, bars: list[Bar]) -> BacktestResult:
        cash = self.initial_cash
        positions: dict[str, Position] = {}
        orders: list[Order] = []
        history: list[Bar] = []

        for bar in bars:
            for signal in self.strategy.on_bar(bar, history):
                price = self.cost_model.execution_price(signal.side, bar.close)
                order = Order(signal.symbol, signal.side, signal.quantity, price)
                if not self.risk.approve(order):
                    continue

                amount = order.quantity * price
                fees = self.cost_model.fees(order.side, order.quantity, price)
                position = positions.setdefault(order.symbol, Position(order.symbol))

                if order.side == Side.BUY and cash >= amount + fees:
                    total_cost = position.avg_cost * position.quantity + amount
                    position.quantity += order.quantity
                    position.avg_cost = total_cost / position.quantity
                    cash -= amount + fees
                    orders.append(order)

                if order.side == Side.SELL and position.quantity >= order.quantity:
                    position.quantity -= order.quantity
                    cash += amount - fees
                    orders.append(order)

            history.append(bar)

        return BacktestResult(cash=cash, positions=positions, orders=orders)
