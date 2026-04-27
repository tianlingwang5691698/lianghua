from pathlib import Path

from app.core.config import Settings


def run_config_checks(settings: Settings, env_path: Path | None = None) -> list[str]:
    errors: list[str] = []

    if env_path is not None and not env_path.exists():
        errors.append(f"missing env file: {env_path}")

    if not settings.database_url:
        errors.append("DATABASE_URL is empty")

    if settings.trading_mode != "paper":
        errors.append("TRADING_MODE must remain paper before live approval")

    if settings.live_trading_enabled:
        errors.append("LIVE_TRADING_ENABLED must remain false before live approval")

    if settings.qmt_enabled:
        errors.append("QMT_ENABLED must remain false before live approval")

    return errors


def format_config_status(settings: Settings, errors: list[str]) -> str:
    lines = [
        f"APP_ENV={settings.app_env}",
        f"TRADING_MODE={settings.trading_mode}",
        f"DATABASE_URL={'set' if settings.database_url else 'empty'}",
        f"LIVE_TRADING_ENABLED={str(settings.live_trading_enabled).lower()}",
        f"QMT_ENABLED={str(settings.qmt_enabled).lower()}",
        f"MANUAL_STOP={str(settings.manual_stop).lower()}",
    ]

    if errors:
        lines.append("STATUS=failed")
        lines.extend(f"ERROR={error}" for error in errors)
    else:
        lines.append("STATUS=ok")

    return "\n".join(lines)
