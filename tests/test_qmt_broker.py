from packages.broker.qmt import QmtBroker, QmtConfig
from packages.core.entities import Order, OrderStatus, Side


def test_qmt_broker_rejects_when_disabled() -> None:
    broker = QmtBroker(QmtConfig(enabled=False))

    result = broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    assert result.status == OrderStatus.REJECTED
    assert result.message == "qmt adapter disabled"


def test_qmt_broker_has_query_placeholders() -> None:
    broker = QmtBroker()

    assert broker.get_cash() == 0.0
    assert broker.get_positions() == {}
