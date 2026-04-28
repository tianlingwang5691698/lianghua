from fastapi import APIRouter

from app.core.config import settings
from app.core.qmt_env_check import run_qmt_env_checks

router = APIRouter(prefix="/qmt", tags=["qmt"])


@router.get("/status")
def qmt_status() -> dict[str, object]:
    configured = bool(settings.qmt_account_id and settings.qmt_client_path)
    env_checks = dict(run_qmt_env_checks(settings))
    return {
        "enabled": settings.qmt_enabled,
        "configured": configured,
        "account_id_set": bool(settings.qmt_account_id),
        "client_path_set": bool(settings.qmt_client_path),
        "live_trading_enabled": settings.live_trading_enabled,
        "market_data": {
            "enabled": settings.qmt_enabled and settings.market_data_provider == "qmt",
            "configured": configured,
            "connected": False,
            "status": "disabled" if not settings.qmt_enabled else "not_connected",
        },
        "environment": env_checks,
    }
