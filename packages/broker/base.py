from abc import ABC, abstractmethod

from packages.core.entities import Fill, Order


class Broker(ABC):
    @abstractmethod
    def place_order(self, order: Order) -> Fill | None:
        raise NotImplementedError
