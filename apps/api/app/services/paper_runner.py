from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import PaperRunResultRecord
from app.services.audit_logger import record_audit_event
from app.services.paper_evaluator import evaluate_paper_run
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from app.services.risk_state import get_manual_stop
from packages.core.entities import OrderStatus
from packages.broker.paper import PaperBroker
from packages.broker.paper_engine import PaperTradingEngine
from packages.data.csv_provider import CsvMarketDataProvider
from packages.strategies.moving_average import MovingAverageCrossStrategy


def run_sample_paper_trading(session: Session) -> dict[str, object]:
    if get_manual_stop():
        record_audit_event(
            session,
            action="sample_paper_run_blocked",
            target_type="paper_run",
            detail="manual_stop=true",
        )
        session.commit()
        return {
            "cash": 0.0,
            "positions": {},
            "orders": 0,
            "blocked": True,
            "reason": "manual_stop",
        }

    provider = CsvMarketDataProvider("data/sample")
    bars = provider.get_bars("000001")
    initial_cash = 10000
    broker = PaperBroker(initial_cash=initial_cash)
    strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
    result = PaperTradingEngine(strategy, broker=broker).run(bars)
    filled_order_count = sum(1 for order in result.orders if order.status == OrderStatus.FILLED)
    rejected_order_count = sum(1 for order in result.orders if order.status == OrderStatus.REJECTED)
    return_rate = (result.cash - initial_cash) / initial_cash
    evaluation_status, evaluation_reason = evaluate_paper_run(
        return_rate,
        rejected_order_count,
        min_return_rate=settings.paper_min_return_rate,
        max_rejected_orders=settings.paper_max_rejected_orders,
    )

    for order_result in result.orders:
        save_paper_order_result(session, order_result)
    sync_paper_positions(session, broker)
    session.add(
        PaperRunResultRecord(
            strategy="moving_average_cross",
            symbol="000001",
            initial_cash=Decimal(str(initial_cash)),
            final_cash=Decimal(str(result.cash)),
            return_rate=Decimal(str(return_rate)),
            order_count=len(result.orders),
            filled_order_count=filled_order_count,
            rejected_order_count=rejected_order_count,
            position_count=len(result.positions),
            evaluation_status=evaluation_status,
            evaluation_reason=evaluation_reason,
            status="completed",
        )
    )
    record_audit_event(
        session,
        action="sample_paper_run_completed",
        target_type="paper_run",
        detail=f"orders={len(result.orders)}",
    )
    session.commit()

    return {
        "cash": result.cash,
        "positions": result.positions,
        "orders": len(result.orders),
        "filled_orders": filled_order_count,
        "rejected_orders": rejected_order_count,
        "return_rate": return_rate,
        "evaluation_status": evaluation_status,
        "evaluation_reason": evaluation_reason,
    }
