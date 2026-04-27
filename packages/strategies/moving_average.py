from collections.abc import Sequence

from packages.core.entities import Bar, Signal, Side
from packages.strategies.base import Strategy


class MovingAverageCrossStrategy(Strategy):
    def __init__(self, short_window: int = 5, long_window: int = 20, quantity: int = 100) -> None:
        if short_window <= 0 or long_window <= 0:
            raise ValueError("windows must be positive")
        if short_window >= long_window:
            raise ValueError("short_window must be less than long_window")
        self.short_window = short_window
        self.long_window = long_window
        self.quantity = quantity

    def on_bar(self, bar: Bar, history: Sequence[Bar]) -> list[Signal]:
        same_symbol_history = [item for item in history if item.symbol == bar.symbol]
        bars = [*same_symbol_history, bar]
        if len(bars) < self.long_window + 1:
            return []

        previous_short = self._average_close(bars[-self.short_window - 1 : -1])
        previous_long = self._average_close(bars[-self.long_window - 1 : -1])
        current_short = self._average_close(bars[-self.short_window :])
        current_long = self._average_close(bars[-self.long_window :])

        if previous_short <= previous_long and current_short > current_long:
            return [Signal(bar.symbol, Side.BUY, self.quantity, "moving average golden cross")]
        if previous_short >= previous_long and current_short < current_long:
            return [Signal(bar.symbol, Side.SELL, self.quantity, "moving average death cross")]
        return []

    @staticmethod
    def _average_close(bars: Sequence[Bar]) -> float:
        return sum(bar.close for bar in bars) / len(bars)
