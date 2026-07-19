from sqlalchemy.orm import Session

from app.api.signals import standard_signals
from app.core.config import settings
from app.models import FillRecord, PositionRecord
from app.services.audit_logger import record_audit_event
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from app.services.risk_state import get_manual_stop
from packages.broker.paper import PaperBroker
from packages.core.entities import BrokerOrderResult, Order, OrderStatus, Position, Side
from packages.risk.basic import BasicRiskManager, RiskConfig, RiskContext

PAPER_INITIAL_CASH = 100000.0


def execute_latest_signal(
    session: Session,
    *,
    symbol: str,
    period: str = "day",
    strategy: str = "moving_average_cross",
    strategy_params: dict[str, object] | None = None,
) -> dict[str, object]:
    if get_manual_stop():
        record_audit_event(session, action="paper_signal_blocked", target_type="order", detail="manual_stop=true")
        session.commit()
        return {"status": "blocked", "reason": "manual_stop"}

    signals = standard_signals(symbol=symbol, period=period, strategy=strategy, **(strategy_params or {}))
    if not signals:
        return {"status": "no_signal", "reason": "no_standard_signal"}

    signal = signals[-1]
    order = Order(
        symbol=str(signal["symbol"]),
        side=Side(str(signal["side"])),
        quantity=int(signal["quantity"]),
        price=float(signal["price"]),
    )
    broker = _load_broker(session)
    risk = BasicRiskManager(config=_risk_config())
    if not risk.approve(order, _risk_context(session, broker, order)):
        result = BrokerOrderResult(order, OrderStatus.REJECTED, message="risk rejected signal order")
    else:
        result = broker.place_order(order)

    record = save_paper_order_result(session, result)
    sync_paper_positions(session, broker)
    record_audit_event(
        session,
        action="paper_signal_executed",
        target_type="order",
        target_id=str(record.id),
        detail=f"strategy={strategy};status={result.status.value};reason={signal['reason']}",
    )
    session.commit()

    return {
        "status": result.status.value,
        "order_id": record.id,
        "symbol": order.symbol,
        "side": order.side.value,
        "quantity": order.quantity,
        "price": order.price,
        "reason": result.message or signal["reason"],
    }


def _load_broker(session: Session) -> PaperBroker:
    broker = PaperBroker(initial_cash=PAPER_INITIAL_CASH)
    for row in session.query(PositionRecord).all():
        avg_cost = float(row.avg_cost)
        broker.positions[row.symbol] = Position(row.symbol, row.quantity, avg_cost)
    fills = session.query(FillRecord).all()
    buy_amount = sum(float(row.price) * row.quantity for row in fills if row.side == "buy")
    sell_amount = sum(float(row.price) * row.quantity for row in fills if row.side == "sell")
    broker.cash = max(0.0, PAPER_INITIAL_CASH - buy_amount + sell_amount)
    return broker


def _risk_config() -> RiskConfig:
    return RiskConfig(
        max_order_quantity=settings.max_order_quantity,
        live_trading_enabled=False,
        manual_stop=get_manual_stop(),
        trading_mode="paper",
        max_single_position_ratio=settings.max_single_position_ratio,
        max_total_position_ratio=settings.max_total_position_ratio,
        daily_loss_limit=settings.daily_loss_limit,
    )


def _risk_context(_session: Session, broker: PaperBroker, _order: Order) -> RiskContext:
    symbol_values = {
        symbol: float(position.quantity) * float(position.avg_cost)
        for symbol, position in broker.positions.items()
        if position.quantity > 0
    }
    total_market_value = sum(symbol_values.values())
    return RiskContext(
        total_assets=broker.cash + total_market_value,
        current_total_market_value=total_market_value,
        current_symbol_market_value=symbol_values,
        daily_pnl=0.0,
    )
