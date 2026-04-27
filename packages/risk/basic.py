from packages.core.entities import Order


class BasicRiskManager:
    def __init__(self, max_order_quantity: int = 10000) -> None:
        self.max_order_quantity = max_order_quantity

    def approve(self, order: Order) -> bool:
        return 0 < order.quantity <= self.max_order_quantity
