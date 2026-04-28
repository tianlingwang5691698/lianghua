import platform
from importlib.util import find_spec
from pathlib import Path

from app.core.config import Settings


def run_qmt_env_checks(settings: Settings) -> list[tuple[str, str]]:
    client_path = Path(settings.qmt_client_path) if settings.qmt_client_path else None
    return [
        ("OS", f"{platform.system()} {platform.machine()}"),
        ("OS_NOTE", _os_note()),
        ("QMT_ENABLED", str(settings.qmt_enabled).lower()),
        ("QMT_CLIENT_PATH", "exists" if client_path and client_path.exists() else "missing_or_not_set"),
        ("QMT_ACCOUNT_ID", "set" if settings.qmt_account_id else "missing"),
        ("XTQUANT", "installed" if find_spec("xtquant") is not None else "missing"),
        ("LIVE_ORDER_EXECUTION", "disabled_by_project_rule"),
    ]


def format_qmt_env_status(rows: list[tuple[str, str]]) -> str:
    return "\n".join(f"{key}={value}" for key, value in rows)


def _os_note() -> str:
    if platform.system() == "Windows":
        return "Windows detected; verify broker QMT or miniQMT client access"
    return "QMT/miniQMT Python trading is usually Windows-only"
