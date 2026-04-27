from abc import ABC, abstractmethod
from collections.abc import Sequence

from packages.core.entities import Bar, Signal


class Strategy(ABC):
    @abstractmethod
    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        raise NotImplementedError
