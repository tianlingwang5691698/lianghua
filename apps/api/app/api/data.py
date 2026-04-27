from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/data", tags=["data"])


@router.get("/status")
def data_status() -> dict[str, object]:
    return {
        "provider": settings.market_data_provider,
        "path": settings.market_data_path,
        "live": False,
    }
