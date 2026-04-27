from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models import AuditLogRecord, Base, FillRecord, OrderRecord, PositionRecord, TradeLogRecord
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from packages.broker.paper import PaperBroker
from packages.core.entities import Order, OrderStatus, Side


def make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return Session(engine)


def test_save_paper_order_result_persists_order_and_fill() -> None:
    session = make_session()
    broker = PaperBroker(initial_cash=10000)
    result = broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    save_paper_order_result(session, result)
    sync_paper_positions(session, broker)
    session.commit()

    assert session.query(OrderRecord).count() == 1
    assert session.query(FillRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 100


def test_save_paper_rejection_logs_warning() -> None:
    session = make_session()
    broker = PaperBroker(initial_cash=100)
    result = broker.place_order(Order("000001.SZ", Side.BUY, 100, 10))

    save_paper_order_result(session, result)
    session.commit()

    assert result.status == OrderStatus.REJECTED
    assert session.query(OrderRecord).one().status == "rejected"
    assert session.query(TradeLogRecord).one().event == "paper_order_rejected"
    assert session.query(AuditLogRecord).one().action == "paper_order_rejected"
