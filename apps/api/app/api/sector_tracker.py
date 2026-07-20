from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.sector_quote_cache import sector_quote_cache
from app.services.trade_voice import build_trade_voice_text, synthesize_trade_voice
from packages.sector_tracker.eastmoney import EastmoneySectorConfig, EastmoneySectorProvider
from packages.sector_tracker.guolian_blocks import GuolianBlockConfig, GuolianBlockProvider
from packages.sector_tracker.store import SectorTrackerStore
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from packages.data.sina_minute_provider import SinaMinuteConfig, SinaMinuteProvider


router = APIRouter(prefix="/sector-tracker", tags=["sector-tracker"])
SUPPORTED_PERIODS = {"5m", "15m", "30m", "60m", "day"}


class RefreshRequest(BaseModel):
    allow_network: bool = False
    kind: str = "watchlist"
    max_sectors: int = Field(default=40, ge=1, le=100)
    period: str = "15m"
    bar_limit: int = Field(default=600, ge=100, le=2000)


class SelectSectorRequest(BaseModel):
    allow_network: bool = False
    code: str
    period: str = "15m"
    bar_limit: int = Field(default=600, ge=100, le=2000)
    max_member_bars: int = Field(default=60, ge=1, le=200)


class AddCustomSectorRequest(BaseModel):
    allow_network: bool = False
    code: str
    period: str = "15m"
    bar_limit: int = Field(default=600, ge=100, le=2000)
    max_member_bars: int = Field(default=60, ge=1, le=200)


class TradeVoiceRequest(BaseModel):
    kind: Literal["buy_near", "buy", "sell_near", "sell"]
    board_name: str = Field(min_length=1, max_length=80)
    stock_name: str = Field(min_length=1, max_length=80)
    price: float | None = Field(default=None, ge=0)
    event_time: str = Field(default="", max_length=32)
    period: str = Field(default="", max_length=8)
    ma_window: int | None = Field(default=None, ge=1, le=1000)
    distance_pct: float | None = Field(default=None, ge=-1000, le=1000)

def _store(network_enabled: bool = False) -> SectorTrackerStore:
    market_root = Path(settings.market_data_cache_path)
    root = market_root.parent / "sector_tracker"
    provider = EastmoneySectorProvider(
        EastmoneySectorConfig(enabled=network_enabled, timeout=settings.market_data_live_quote_timeout + 6)
    )
    guolian = GuolianBlockProvider(
        GuolianBlockConfig(
            root=Path(settings.guolian_block_path).expanduser(),
            watchlist_root=Path(settings.guolian_watchlist_path).expanduser(),
        )
    )
    stock_provider = TencentQuoteProvider(
        TencentQuoteConfig(enabled=network_enabled, timeout=settings.market_data_live_quote_timeout + 4)
    )
    fallback_minute_provider = SinaMinuteProvider(
        SinaMinuteConfig(enabled=network_enabled, timeout=settings.market_data_live_quote_timeout + 6)
    )
    return SectorTrackerStore(root, provider, guolian, stock_provider, fallback_minute_provider)


@router.get("/scan")
def scan(
    short_ma: int = 77,
    long_ma: int = 99,
    kind: str = "all",
    q: str = "",
    limit: int = 200,
    period: str = "15m",
) -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    _validate_period(period)
    rows = _store().scan(short_ma=short_ma, long_ma=long_ma, kind=kind, query=q, period=period)
    return {
        "short_ma": short_ma,
        "long_ma": long_ma,
        "kind": kind,
        "period": period,
        "total": len(rows),
        "cached": sum(1 for row in rows if row.get("ready")),
        "signals": sum(1 for row in rows if row.get("signal_now")),
        "breakdowns": sum(1 for row in rows if row.get("breakdown_now")),
        "rows": rows[: min(max(limit, 1), 1000)],
    }


@router.get("/search")
def search(q: str, limit: int = 20) -> dict[str, object]:
    query = q.strip()
    if not query:
        return {"query": "", "rows": []}
    try:
        rows = _store(network_enabled=True).search_remote_catalog(query, limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"sector search failed: {str(exc)[:160]}") from exc
    return {"query": query, "rows": rows}


@router.post("/custom")
def add_custom_sector(request: AddCustomSectorRequest) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="sector import requires allow_network=true")
    _validate_period(request.period)
    try:
        return _store(network_enabled=True).add_custom_sector(
            request.code,
            period=request.period,
            limit=request.bar_limit,
            max_member_bars=request.max_member_bars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"sector import failed: {str(exc)[:160]}") from exc


@router.delete("/custom/{code}")
def remove_custom_sector(code: str) -> dict[str, object]:
    removed = _store().remove_custom_sector(code)
    if not removed:
        raise HTTPException(status_code=404, detail="custom sector not found")
    return {"code": code.upper(), "removed": True}


@router.get("/detail/{code}")
def detail(code: str, short_ma: int = 77, long_ma: int = 99, period: str = "15m") -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    _validate_period(period)
    store = _store()
    sector = next((row for row in store.read_catalog() if row.get("code") == code.upper()), None)
    if sector is None:
        raise HTTPException(status_code=404, detail="sector not found")
    return store.detail(sector, short_ma=short_ma, long_ma=long_ma, period=period)


@router.get("/live/{code}")
def live_snapshot(code: str, period: str = "15m", short_ma: int = 77, long_ma: int = 99) -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    _validate_period(period)
    store = _store()
    sector = next((row for row in store.read_catalog() if row.get("code") == code.upper()), None)
    if sector is None:
        raise HTTPException(status_code=404, detail="sector not found")
    sector_quote_cache.focus(code)
    payload = store.live_snapshot(
        sector,
        period=period,
        short_ma=short_ma,
        long_ma=long_ma,
        quote_map=sector_quote_cache.quotes(),
    )
    payload["quote_cache"] = sector_quote_cache.status()
    return payload

@router.post("/voice")
def trade_voice(request: TradeVoiceRequest) -> Response:
    try:
        text = build_trade_voice_text(**request.model_dump())
        audio = synthesize_trade_voice(text)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/refresh")
def refresh(request: RefreshRequest) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="network refresh requires allow_network=true")
    _validate_period(request.period)
    store = _store(network_enabled=True)
    catalog = store.refresh_catalog()
    candidates = [row for row in catalog if request.kind == "all" or row.get("kind") == request.kind]
    candidates.sort(key=lambda row: float(row.get("change_pct") or -999), reverse=True)
    selected = candidates[: request.max_sectors]
    result = store.refresh_many(selected, period=request.period, limit=request.bar_limit)
    return {"catalog": len(catalog), "requested": len(selected), **result}


@router.post("/select")
def select_sector(request: SelectSectorRequest) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="sector selection requires allow_network=true")
    _validate_period(request.period)
    store = _store(network_enabled=True)
    sector = next((row for row in store.read_catalog() if row.get("code") == request.code.upper()), None)
    if sector is None:
        raise HTTPException(status_code=404, detail="sector not found")
    return store.refresh_sector_members(
        sector,
        period=request.period,
        limit=request.bar_limit,
        max_member_bars=request.max_member_bars,
    )


def _validate_ma(short_ma: int, long_ma: int) -> None:
    if not 2 <= short_ma <= 500 or not 2 <= long_ma <= 500:
        raise HTTPException(status_code=400, detail="MA window must be between 2 and 500")
    if short_ma == long_ma:
        raise HTTPException(status_code=400, detail="MA windows must be different")


def _validate_period(period: str) -> None:
    if period not in SUPPORTED_PERIODS:
        raise HTTPException(status_code=400, detail="sector tracker supports 5m/15m/30m/60m/day bars")
