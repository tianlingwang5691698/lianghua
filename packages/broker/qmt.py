from dataclasses import dataclass

from packages.broker.base import Broker
from packages.core.entities import BrokerOrderResult, Order, OrderStatus, Position


@dataclass(frozen=True)
class QmtConfig:
    account_id: str = ""
    client_path: str = ""
    enabled: bool = False


class QmtBroker(Broker):
    def __init__(self, config: QmtConfig | None = None) -> None:
        self.config = config or QmtConfig()

    def place_order(self, order: Order) -> BrokerOrderResult:
        if not self.config.enabled:
            return BrokerOrderResult(order, OrderStatus.REJECTED, message="qmt adapter disabled")
        return BrokerOrderResult(order, OrderStatus.REJECTED, message="qmt adapter not implemented")

    def get_cash(self) -> float:
        return 0.0

    def get_positions(self) -> dict[str, Position]:
        return {}
