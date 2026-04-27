from datetime import date

import pytest

from packages.core.entities import Bar, Side
from packages.strategies.buy_and_hold import BuyAndHoldStrategy


def make_bar(symbol: str = "000001.SZ") -> Bar:
    return Bar(symbol, date(2026, 1, 1), 10, 10, 10, 10, 10000)


def test_buy_and_hold_emits_one_buy_signal_per_symbol() -> None:
    strategy = BuyAndHoldStrategy(quantity=100)

    first = strategy.on_bar(make_bar(), [])
    second = strategy.on_bar(make_bar(), [make_bar()])

    assert len(first) == 1
    assert first[0].side == Side.BUY
    assert first[0].quantity == 100
    assert second == []


def test_buy_and_hold_rejects_invalid_quantity() -> None:
    with pytest.raises(ValueError, match="quantity must be positive"):
        BuyAndHoldStrategy(quantity=0)
