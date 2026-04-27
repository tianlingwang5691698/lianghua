from pathlib import Path

from apps.api.app.core.config import Settings
from apps.api.app.core.config_check import format_config_status, run_config_checks


def test_config_check_accepts_default_safe_settings(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_ENV=local\n")

    errors = run_config_checks(Settings(_env_file=None), env_file)

    assert errors == []


def test_config_check_rejects_live_flags() -> None:
    settings = Settings(
        _env_file=None,
        trading_mode="live",
        live_trading_enabled=True,
        qmt_enabled=True,
    )

    errors = run_config_checks(settings)

    assert "TRADING_MODE must remain paper before live approval" in errors
    assert "LIVE_TRADING_ENABLED must remain false before live approval" in errors
    assert "QMT_ENABLED must remain false before live approval" in errors
    assert "STATUS=failed" in format_config_status(settings, errors)
