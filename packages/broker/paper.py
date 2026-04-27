from packages.broker.base import Broker
from packages.core.entities import Fill, Order


class PaperBroker(Broker):
    def place_order(self, order: Order) -> Fill | None:
        if order.price is None:
            return None
        return Fill(
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            price=order.price,
        )
