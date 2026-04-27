from abc import ABC, abstractmethod

from packages.core.entities import BrokerOrderResult, Order, Position


class Broker(ABC):
    @abstractmethod
    def place_order(self, order: Order) -> BrokerOrderResult:
        raise NotImplementedError

    @abstractmethod
    def get_cash(self) -> float:
        raise NotImplementedError

    @abstractmethod
    def get_positions(self) -> dict[str, Position]:
        raise NotImplementedError
