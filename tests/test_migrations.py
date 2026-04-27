from pathlib import Path


def test_initial_migration_exists() -> None:
    migration = Path("apps/api/migrations/versions/0001_initial_trading_tables.py")

    assert migration.exists()
    assert "def upgrade" in migration.read_text()
