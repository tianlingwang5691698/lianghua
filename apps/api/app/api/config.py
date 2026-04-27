from fastapi import APIRouter

from app.core.config import settings
from app.core.config_check import run_config_checks

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/status")
def config_status() -> dict[str, object]:
    errors = run_config_checks(settings)
    return {
        "app_env": settings.app_env,
        "trading_mode": settings.trading_mode,
        "database_url_set": bool(settings.database_url),
        "live_trading_enabled": settings.live_trading_enabled,
        "qmt_enabled": settings.qmt_enabled,
        "manual_stop": settings.manual_stop,
        "paper_min_return_rate": settings.paper_min_return_rate,
        "paper_max_rejected_orders": settings.paper_max_rejected_orders,
        "ok": not errors,
        "errors": errors,
    }
