from collections.abc import Sequence

from packages.core.entities import Bar, Signal, Side
from packages.strategies.base import Strategy


class BuyAndHoldStrategy(Strategy):
    def __init__(self, quantity: int = 100) -> None:
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self.quantity = quantity
        self._bought_symbols: set[str] = set()

    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        if bar.symbol in self._bought_symbols:
            return []
        self._bought_symbols.add(bar.symbol)
        return [Signal(bar.symbol, Side.BUY, self.quantity, "buy and hold initial entry")]
