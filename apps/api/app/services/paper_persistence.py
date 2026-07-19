from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import FillRecord, OrderRecord, PositionRecord, TradeLogRecord
from app.services.audit_logger import record_audit_event
from packages.broker.paper import PaperBroker
from packages.core.entities import BrokerOrderResult, OrderStatus


def save_paper_order_result(
    session: Session,
    result: BrokerOrderResult,
    *,
    source: str = "paper",
    reason: str | None = None,
) -> OrderRecord:
    order = OrderRecord(
        symbol=result.order.symbol,
        side=result.order.side.value,
        quantity=result.order.quantity,
        price=Decimal(str(result.order.price)) if result.order.price is not None else None,
        status=result.status.value,
        source=source,
        reason=reason or result.message or None,
    )
    session.add(order)
    session.flush()

    if result.fill is not None:
        session.add(
            FillRecord(
                order_id=order.id,
                symbol=result.fill.symbol,
                side=result.fill.side.value,
                quantity=result.fill.quantity,
                price=Decimal(str(result.fill.price)),
            )
        )

    if result.status == OrderStatus.REJECTED:
        session.add(TradeLogRecord(level="warning", event="paper_order_rejected", message=result.message))
        record_audit_event(
            session,
            action="paper_order_rejected",
            target_type="order",
            target_id=str(order.id),
            detail=result.message,
        )

    return order


def sync_paper_positions(session: Session, broker: PaperBroker) -> None:
    for symbol, position in broker.positions.items():
        record = session.query(PositionRecord).filter(PositionRecord.symbol == symbol).one_or_none()
        if record is None:
            record = PositionRecord(symbol=symbol)
            session.add(record)
        record.quantity = position.quantity
        record.available_quantity = position.quantity
        record.avg_cost = Decimal(str(position.avg_cost))
