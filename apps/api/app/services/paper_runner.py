from sqlalchemy.orm import Session

from app.services.audit_logger import record_audit_event
from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from app.services.risk_state import get_manual_stop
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
    broker = PaperBroker(initial_cash=10000)
    strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
    result = PaperTradingEngine(strategy, broker=broker).run(bars)

    for order_result in result.orders:
        save_paper_order_result(session, order_result)
    sync_paper_positions(session, broker)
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
    }
