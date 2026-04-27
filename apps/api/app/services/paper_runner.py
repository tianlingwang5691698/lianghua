from sqlalchemy.orm import Session

from app.services.paper_persistence import save_paper_order_result, sync_paper_positions
from packages.broker.paper import PaperBroker
from packages.broker.paper_engine import PaperTradingEngine
from packages.data.csv_loader import load_bars_from_csv
from packages.strategies.moving_average import MovingAverageCrossStrategy


def run_sample_paper_trading(session: Session) -> dict[str, object]:
    bars = load_bars_from_csv("data/sample/000001.csv")
    broker = PaperBroker(initial_cash=10000)
    strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
    result = PaperTradingEngine(strategy, broker=broker).run(bars)

    for order_result in result.orders:
        save_paper_order_result(session, order_result)
    sync_paper_positions(session, broker)
    session.commit()

    return {
        "cash": result.cash,
        "positions": result.positions,
        "orders": len(result.orders),
    }
