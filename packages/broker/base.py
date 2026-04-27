from abc import ABC, abstractmethod

from packages.core.entities import BrokerOrderResult, Order


class Broker(ABC):
    @abstractmethod
    def place_order(self, order: Order) -> BrokerOrderResult:
        raise NotImplementedError
