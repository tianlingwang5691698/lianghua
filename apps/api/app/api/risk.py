from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/status")
def risk_status() -> dict[str, object]:
    return {
        "trading_mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
        "manual_stop": settings.manual_stop,
        "max_order_quantity": settings.max_order_quantity,
        "max_single_position_ratio": settings.max_single_position_ratio,
        "max_total_position_ratio": settings.max_total_position_ratio,
        "daily_loss_limit": settings.daily_loss_limit,
    }
