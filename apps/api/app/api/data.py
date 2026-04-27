import csv
from importlib.util import find_spec
from datetime import date
from pathlib import Path

from fastapi import APIRouter

from app.core.config import settings
from packages.data.akshare_provider import AkShareConfig, AkShareProvider
from packages.data.csv_provider import CsvMarketDataProvider
from packages.data.tushare_provider import TushareConfig, TushareProvider

router = APIRouter(prefix="/data", tags=["data"])

DEFAULT_A_SHARE_SYMBOLS = [
    "000001.SZ",
    "600519.SH",
    "300750.SZ",
    "601318.SH",
    "000858.SZ",
]


@router.get("/status")
def data_status() -> dict[str, object]:
    akshare_installed = find_spec("akshare") is not None
    real_market_enabled = settings.market_data_provider == "akshare" and settings.akshare_enabled
    return {
        "provider": settings.market_data_provider,
        "path": settings.market_data_path,
        "live": False,
        "real_market_enabled": real_market_enabled,
        "akshare_enabled": settings.akshare_enabled,
        "akshare_installed": akshare_installed,
        "ready_for_real_market": real_market_enabled and akshare_installed,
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


@router.get("/symbols")
def symbols() -> list[dict[str, str]]:
    if settings.market_data_provider == "akshare" and settings.akshare_enabled:
        return [{"symbol": symbol, "source": "akshare"} for symbol in DEFAULT_A_SHARE_SYMBOLS]
    if settings.market_data_provider != "csv":
        return []
    rows: list[dict[str, str]] = []
    for path in sorted(Path(settings.market_data_path).glob("*.csv")):
        symbol = _read_csv_symbol(path) or _format_symbol(path.stem)
        rows.append({"symbol": symbol, "source": "csv"})
    return rows


def _market_data_provider():
    if settings.market_data_provider == "akshare":
        return AkShareProvider(AkShareConfig(enabled=settings.akshare_enabled, adjust=settings.akshare_adjust))
    if settings.market_data_provider == "tushare":
        return TushareProvider(TushareConfig(token=settings.tushare_token, enabled=settings.tushare_enabled))
    return CsvMarketDataProvider(settings.market_data_path)


def _read_csv_symbol(path: Path) -> str | None:
    try:
        with path.open(newline="") as file:
            row = next(csv.DictReader(file), None)
    except OSError:
        return None
    if not row:
        return None
    value = row.get("symbol")
    return value if value else None


def _format_symbol(value: str) -> str:
    if "." in value:
        return value
    if value.startswith(("6", "9")):
        return f"{value}.SH"
    return f"{value}.SZ"
