from packages.broker.paper import PaperBroker
from packages.core.entities import Order, OrderStatus, Side


def test_paper_broker_buy_updates_cash_and_position() -> None:
    broker = PaperBroker(initial_cash=10000)

    result = broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    assert result.status == OrderStatus.FILLED
    assert broker.cash == 9000
    assert broker.positions["000001.SZ"].quantity == 100
    assert broker.orders == [result]


def test_paper_broker_rejects_insufficient_cash() -> None:
    broker = PaperBroker(initial_cash=100)

    result = broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    assert result.status == OrderStatus.REJECTED
    assert broker.cash == 100


def test_paper_broker_sell_updates_position_and_cash() -> None:
    broker = PaperBroker(initial_cash=10000)
    broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    result = broker.place_order(Order("000001.SZ", Side.SELL, 40, 12))

    assert result.status == OrderStatus.FILLED
    assert broker.cash == 9480
    assert broker.positions["000001.SZ"].quantity == 60
