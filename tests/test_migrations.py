from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_initial_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0001_initial_trading_tables.py")

    assert migration.exists()
    assert "def upgrade" in migration.read_text()


def test_audit_log_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0002_add_audit_logs.py")

    assert migration.exists()
    assert 'revision = "0002"' in migration.read_text()


def test_paper_run_results_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0003_add_paper_run_results.py")

    assert migration.exists()
    assert 'revision = "0003"' in migration.read_text()


def test_paper_run_metrics_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0004_add_paper_run_metrics.py")

    assert migration.exists()
    assert 'revision = "0004"' in migration.read_text()


def test_paper_run_evaluation_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0005_add_paper_run_evaluation.py")

    assert migration.exists()
    assert 'revision = "0005"' in migration.read_text()


def test_research_events_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0006_add_research_events.py")

    assert migration.exists()
    assert 'revision = "0006"' in migration.read_text()


def test_daily_plan_items_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0007_add_daily_plan_items.py")

    assert migration.exists()
    assert 'revision = "0007"' in migration.read_text()


def test_daily_plan_outcomes_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0008_add_daily_plan_outcomes.py")

    assert migration.exists()
    assert 'revision = "0008"' in migration.read_text()


def test_alembic_upgrade_creates_trading_tables(tmp_path) -> None:
    db_path = tmp_path / "migration-test.db"
    config = Config("apps/api/alembic.ini")
    config.set_main_option("script_location", "apps/api/migrations")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{db_path}")
    tables = set(inspect(engine).get_table_names())
    assert {
        "orders",
        "fills",
        "positions",
        "trade_logs",
        "audit_logs",
        "paper_run_results",
        "research_events",
        "daily_plan_items",
        "alembic_version",
    }.issubset(tables)
