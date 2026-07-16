from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from packages.sector_tracker.eastmoney import EastmoneySectorConfig, EastmoneySectorProvider
from packages.sector_tracker.store import SectorTrackerStore


router = APIRouter(prefix="/sector-tracker", tags=["sector-tracker"])


class RefreshRequest(BaseModel):
    allow_network: bool = False
    kind: str = "industry"
    max_sectors: int = Field(default=12, ge=1, le=40)
    period: str = "5m"
    bar_limit: int = Field(default=180, ge=100, le=2000)


def _store(network_enabled: bool = False) -> SectorTrackerStore:
    market_root = Path(settings.market_data_cache_path)
    root = market_root.parent / "sector_tracker"
    provider = EastmoneySectorProvider(
        EastmoneySectorConfig(enabled=network_enabled, timeout=settings.market_data_live_quote_timeout + 6)
    )
    return SectorTrackerStore(root, provider)


@router.get("/scan")
def scan(
    short_ma: int = 77,
    long_ma: int = 99,
    kind: str = "all",
    q: str = "",
    limit: int = 200,
) -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    rows = _store().scan(short_ma=short_ma, long_ma=long_ma, kind=kind, query=q)
    return {
        "short_ma": short_ma,
        "long_ma": long_ma,
        "kind": kind,
        "total": len(rows),
        "cached": sum(1 for row in rows if row.get("ready")),
        "signals": sum(1 for row in rows if row.get("signal_now")),
        "rows": rows[: min(max(limit, 1), 1000)],
    }


@router.get("/detail/{code}")
def detail(code: str, short_ma: int = 77, long_ma: int = 99) -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    store = _store()
    sector = next((row for row in store.read_catalog() if row.get("code") == code.upper()), None)
    if sector is None:
        raise HTTPException(status_code=404, detail="sector not found")
    bars = store.read_bars(code)
    return {**sector, "bars": bars}


@router.post("/refresh")
def refresh(request: RefreshRequest) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="network refresh requires allow_network=true")
    if request.period != "5m":
        raise HTTPException(status_code=400, detail="MVP only supports original 5m sector bars")
    store = _store(network_enabled=True)
    catalog = store.refresh_catalog()
    candidates = [row for row in catalog if request.kind == "all" or row.get("kind") == request.kind]
    candidates.sort(key=lambda row: float(row.get("change_pct") or -999), reverse=True)
    selected = candidates[: request.max_sectors]
    result = store.refresh_many(selected, period=request.period, limit=request.bar_limit)
    return {"catalog": len(catalog), "requested": len(selected), **result}


def _validate_ma(short_ma: int, long_ma: int) -> None:
    if not 2 <= short_ma <= 500 or not 2 <= long_ma <= 500:
        raise HTTPException(status_code=400, detail="MA window must be between 2 and 500")
    if short_ma == long_ma:
        raise HTTPException(status_code=400, detail="MA windows must be different")
