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


def test_qmt_account_query_is_disabled_snapshot() -> None:
    broker = QmtBroker(QmtConfig(account_id="paper-qmt", enabled=False))

    snapshot = broker.query_account()

    assert snapshot.account_id == "paper-qmt"
    assert snapshot.connected is False
    assert snapshot.status == "disabled"
    assert snapshot.cash == 0.0
    assert snapshot.message == "qmt adapter disabled"


def test_qmt_positions_query_is_disabled_empty_snapshot() -> None:
    broker = QmtBroker(QmtConfig(enabled=False))

    snapshot = broker.query_positions()

    assert snapshot.connected is False
    assert snapshot.status == "disabled"
    assert snapshot.positions == []
    assert snapshot.message == "qmt adapter disabled"


def test_qmt_orders_query_is_disabled_empty_snapshot() -> None:
    broker = QmtBroker(QmtConfig(enabled=False))

    snapshot = broker.query_orders()

    assert snapshot.connected is False
    assert snapshot.status == "disabled"
    assert snapshot.orders == []
    assert snapshot.message == "qmt adapter disabled"
