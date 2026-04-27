from packages.broker.base import Broker
from packages.core.entities import BrokerOrderResult, Fill, Order, OrderStatus, Position, Side


class PaperBroker(Broker):
    def __init__(self, initial_cash: float = 100000.0) -> None:
        self.cash = initial_cash
        self.positions: dict[str, Position] = {}
        self.orders: list[BrokerOrderResult] = []

    def place_order(self, order: Order) -> BrokerOrderResult:
        result = self._execute(order)
        self.orders.append(result)
        return result

    def _execute(self, order: Order) -> BrokerOrderResult:
        if order.price is None:
            return BrokerOrderResult(order, OrderStatus.REJECTED, message="price is required")
        if order.quantity <= 0:
            return BrokerOrderResult(order, OrderStatus.REJECTED, message="quantity must be positive")

        amount = order.quantity * order.price
        position = self.positions.setdefault(order.symbol, Position(order.symbol))

        if order.side == Side.BUY:
            if self.cash < amount:
                return BrokerOrderResult(order, OrderStatus.REJECTED, message="insufficient cash")
            total_cost = position.avg_cost * position.quantity + amount
            position.quantity += order.quantity
            position.avg_cost = total_cost / position.quantity
            self.cash -= amount

        if order.side == Side.SELL:
            if position.quantity < order.quantity:
                return BrokerOrderResult(order, OrderStatus.REJECTED, message="insufficient position")
            position.quantity -= order.quantity
            self.cash += amount

        fill = Fill(order.symbol, order.side, order.quantity, order.price)
        return BrokerOrderResult(order, OrderStatus.FILLED, fill=fill)


    def get_cash(self) -> float:
        return self.cash

    def get_positions(self) -> dict[str, Position]:
        return self.positions
