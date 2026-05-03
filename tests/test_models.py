from app.models import Base


def test_trading_tables_registered() -> None:
    assert {
        "orders",
        "fills",
        "positions",
        "trade_logs",
        "audit_logs",
        "paper_run_results",
        "research_events",
        "daily_plan_items",
    }.issubset(Base.metadata.tables.keys())
