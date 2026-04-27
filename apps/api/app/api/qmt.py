from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/qmt", tags=["qmt"])


@router.get("/status")
def qmt_status() -> dict[str, object]:
    return {
        "enabled": settings.qmt_enabled,
        "configured": bool(settings.qmt_account_id and settings.qmt_client_path),
        "account_id_set": bool(settings.qmt_account_id),
        "client_path_set": bool(settings.qmt_client_path),
        "live_trading_enabled": settings.live_trading_enabled,
    }
