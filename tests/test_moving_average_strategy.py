from datetime import date, timedelta

from packages.core.entities import Bar, Side
from packages.strategies.moving_average import MovingAverageCrossStrategy


def make_bar(index: int, close: float) -> Bar:
    return Bar("000001.SZ", date(2026, 1, 1) + timedelta(days=index), close, close, close, close, 10000)


def test_moving_average_golden_cross_signal() -> None:
    strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
    history = [make_bar(0, 10), make_bar(1, 8), make_bar(2, 8)]

    signals = strategy.on_bar(make_bar(3, 12), history)

    assert len(signals) == 1
    assert signals[0].side == Side.BUY


def test_moving_average_death_cross_signal() -> None:
    strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
    history = [make_bar(0, 8), make_bar(1, 12), make_bar(2, 12)]

    signals = strategy.on_bar(make_bar(3, 8), history)

    assert len(signals) == 1
    assert signals[0].side == Side.SELL
