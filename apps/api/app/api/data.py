from importlib.util import find_spec
from datetime import date

from fastapi import APIRouter

from app.core.config import settings
from packages.data.akshare_provider import AkShareConfig, AkShareProvider
from packages.data.csv_provider import CsvMarketDataProvider
from packages.data.tushare_provider import TushareConfig, TushareProvider

router = APIRouter(prefix="/data", tags=["data"])


@router.get("/status")
def data_status() -> dict[str, object]:
    return {
        "provider": settings.market_data_provider,
        "path": settings.market_data_path,
        "live": False,
        "akshare_enabled": settings.akshare_enabled,
        "akshare_installed": find_spec("akshare") is not None,
        "tushare_enabled": settings.tushare_enabled,
        "tushare_token_set": bool(settings.tushare_token),
    }


@router.get("/bars")
def bars(symbol: str = "000001.SZ", start: date | None = None, end: date | None = None, limit: int = 60) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 240)
    provider = _market_data_provider()
    rows = provider.get_bars(symbol=symbol, start=start, end=end)[-safe_limit:]
    return [
        {
            "symbol": row.symbol,
            "trade_date": row.trade_date.isoformat(),
            "open": row.open,
            "high": row.high,
            "low": row.low,
            "close": row.close,
            "volume": row.volume,
        }
        for row in rows
    ]


def _market_data_provider():
    if settings.market_data_provider == "akshare":
        return AkShareProvider(AkShareConfig(enabled=settings.akshare_enabled, adjust=settings.akshare_adjust))
    if settings.market_data_provider == "tushare":
        return TushareProvider(TushareConfig(token=settings.tushare_token, enabled=settings.tushare_enabled))
    return CsvMarketDataProvider(settings.market_data_path)
