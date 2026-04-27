from pydantic import BaseModel
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.services.audit_logger import record_audit_event
from app.services.risk_state import get_manual_stop, set_manual_stop

router = APIRouter(prefix="/risk", tags=["risk"])


class ManualStopRequest(BaseModel):
    enabled: bool
    actor: str = "system"


@router.get("/status")
def risk_status() -> dict[str, object]:
    return {
        "trading_mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
        "manual_stop": get_manual_stop(),
        "max_order_quantity": settings.max_order_quantity,
        "max_single_position_ratio": settings.max_single_position_ratio,
        "max_total_position_ratio": settings.max_total_position_ratio,
        "daily_loss_limit": settings.daily_loss_limit,
    }


@router.get("/manual-stop")
def manual_stop_status() -> dict[str, bool]:
    return {"enabled": get_manual_stop()}


@router.post("/manual-stop")
def update_manual_stop(payload: ManualStopRequest, db: Session = Depends(get_db)) -> dict[str, bool]:
    enabled = set_manual_stop(payload.enabled)
    record_audit_event(
        db,
        action="manual_stop_enabled" if enabled else "manual_stop_disabled",
        target_type="risk",
        actor=payload.actor,
        detail=f"enabled={str(enabled).lower()}",
    )
    db.commit()
    return {"enabled": enabled}
