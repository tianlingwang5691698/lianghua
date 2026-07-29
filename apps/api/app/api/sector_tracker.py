from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.paper_auto_trader import build_auto_trade_alerts
from app.services.sector_quote_cache import sector_quote_cache
from app.services.trade_voice import build_trade_voice_text, synthesize_trade_voice
from packages.sector_tracker.eastmoney import EastmoneySectorConfig, EastmoneySectorProvider
from packages.sector_tracker.guolian_blocks import GuolianBlockConfig, GuolianBlockProvider
from packages.sector_tracker.emotion_pilot import analyze_emotion_pilot
from packages.sector_tracker.store import SectorTrackerStore
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from packages.data.sina_minute_provider import SinaMinuteConfig, SinaMinuteProvider


router = APIRouter(prefix="/sector-tracker", tags=["sector-tracker"])
SUPPORTED_PERIODS = {"5m", "15m", "30m", "60m", "day", "week"}
SYNC_PERIOD_LIMITS = {"5m": 600, "15m": 480, "30m": 360, "60m": 300, "day": 250, "week": 250}
_refresh_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sector-refresh")
_refresh_cycle_lock = Lock()
_refresh_jobs: dict[str, dict[str, object]] = {}
_refresh_jobs_lock = Lock()
_scan_cache: dict[tuple[object, ...], list[dict[str, object]]] = {}
_scan_cache_lock = Lock()


class RefreshRequest(BaseModel):
    allow_network: bool = False
    kind: str = "watchlist"
    max_sectors: int = Field(default=40, ge=1, le=100)
    period: str = "15m"
    bar_limit: int = Field(default=600, ge=100, le=2000)
    all_periods: bool = False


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
    max_member_bars: int = Field(default=200, ge=1, le=200)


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
    rows = _cached_scan(short_ma=short_ma, long_ma=long_ma, kind=kind, query=q, period=period)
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


def _cached_scan(
    *,
    short_ma: int,
    long_ma: int,
    kind: str,
    query: str,
    period: str,
) -> list[dict[str, object]]:
    key = (
        short_ma,
        long_ma,
        kind,
        query.strip().lower(),
        period,
        settings.market_data_cache_path,
        settings.guolian_block_path,
        settings.guolian_watchlist_path,
    )
    with _scan_cache_lock:
        cached = _scan_cache.get(key)
        if cached is not None:
            return [dict(row) for row in cached]
        persisted = _read_persisted_scan(key)
        if persisted is not None:
            _scan_cache[key] = persisted
            return [dict(row) for row in persisted]
        rows = _store().scan(short_ma=short_ma, long_ma=long_ma, kind=kind, query=query, period=period)
        _scan_cache[key] = [dict(row) for row in rows]
        _write_persisted_scan(key, rows)
        return rows


def _clear_scan_cache() -> None:
    with _scan_cache_lock:
        _scan_cache.clear()
        cache_root = _scan_cache_root()
        if cache_root.exists():
            for path in cache_root.glob("*.json"):
                path.unlink(missing_ok=True)


def _scan_cache_root() -> Path:
    return Path(settings.market_data_cache_path).parent / "sector_tracker" / "scan_results"


def _scan_cache_path(key: tuple[object, ...]) -> Path:
    digest = sha256(repr(key).encode("utf-8")).hexdigest()[:24]
    return _scan_cache_root() / f"{digest}.json"


def _read_persisted_scan(key: tuple[object, ...]) -> list[dict[str, object]] | None:
    path = _scan_cache_path(key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        return None
    return [dict(row) for row in payload]


def _write_persisted_scan(key: tuple[object, ...], rows: list[dict[str, object]]) -> None:
    path = _scan_cache_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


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


@router.get("/emotion-pilot/{symbol}")
def emotion_pilot(symbol: str, name: str = "") -> dict[str, object]:
    normalized = symbol.upper()
    if not _is_stock_symbol(normalized):
        raise HTTPException(status_code=400, detail="invalid stock symbol")
    display_name = name.strip()[:40] or normalized
    store = _store()
    sector_quote_cache.focus_symbols([normalized])
    quote = dict(sector_quote_cache.quotes().get(normalized) or {})
    bars_by_period = {
        period: store.read_member_bars(normalized, period)
        for period in ("5m", "15m", "60m", "day", "week")
    }
    latest = quote.get("latest")
    if not isinstance(latest, (int, float)) or isinstance(latest, bool):
        fallback = bars_by_period["5m"] or bars_by_period["day"]
        latest = float(fallback[-1]["close"]) if fallback else 0.0
    change_pct = quote.get("change_pct")
    return analyze_emotion_pilot(
        bars_by_period,
        symbol=normalized,
        name=display_name,
        latest_price=float(latest),
        change_pct=float(change_pct) if isinstance(change_pct, (int, float)) and not isinstance(change_pct, bool) else None,
        as_of=str(quote.get("latest_time") or "") or None,
    )


@router.get("/live/{code}")
def live_snapshot(code: str, period: str = "15m", short_ma: int = 77, long_ma: int = 99) -> dict[str, object]:
    _validate_ma(short_ma, long_ma)
    _validate_period(period)
    store = _store()
    sector = next((row for row in store.read_catalog() if row.get("code") == code.upper()), None)
    if sector is None:
        raise HTTPException(status_code=404, detail="sector not found")
    sector_quote_cache.focus(code)
    current = store.live_snapshot(
        sector,
        period=period,
        short_ma=short_ma,
        long_ma=long_ma,
        quote_map=sector_quote_cache.quotes(),
    )
    payload = dict(current)
    payload.pop("boards", None)
    payload.pop("board_bars", None)
    candidate_codes = {
        str(row.get("board_code") or "")
        for row in list(current.get("alerts") or [])
        if row.get("entity_type") == "stock"
        and row.get("direction") == "breakout"
        and (
            row.get("alert_type") == "confirm"
            or (row.get("alert_type") == "cross" and row.get("trend_confirmed") is True)
        )
    }
    trade_periods: dict[str, object] = {period: current}
    if period == "5m" and candidate_codes:
        for higher_period in ("15m", "30m", "60m"):
            trade_periods[higher_period] = _cached_board_snapshots(
                store, candidate_codes, higher_period, short_ma, long_ma
            )
    elif period == "15m" and candidate_codes:
        trade_periods["week"] = _cached_board_snapshots(store, candidate_codes, "week", short_ma, long_ma)
    payload.update(build_auto_trade_alerts(trade_periods))
    quote_cache_status = sector_quote_cache.status()
    payload["quote_cache"] = quote_cache_status
    if quote_cache_status.get("last_error"):
        payload["error"] = quote_cache_status["last_error"]
    return payload


@router.post("/voice")
def trade_voice(request: TradeVoiceRequest) -> Response:
    try:
        text = build_trade_voice_text(**request.model_dump())
        audio = synthesize_trade_voice(text)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


def _cached_board_snapshots(
    store: SectorTrackerStore,
    board_codes: set[str],
    period: str,
    short_ma: int,
    long_ma: int,
) -> dict[str, object]:
    catalog = {str(row.get("code") or ""): row for row in store.read_catalog()}
    boards = {
        code: store._live_sector_snapshot(
            dict(catalog[code]),
            store.read_members(code),
            {},
            period,
            short_ma,
            long_ma,
        )
        for code in board_codes
        if code in catalog
    }
    return {"boards": boards}


@router.post("/refresh")
def refresh(request: RefreshRequest) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="network refresh requires allow_network=true")
    _validate_period(request.period)
    job_id = uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with _refresh_jobs_lock:
        _refresh_jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "period": request.period,
            "periods": list(SYNC_PERIOD_LIMITS) if request.all_periods else [request.period],
            "done": 0,
            "total": 0,
            "failed": 0,
            "current": "等待启动",
            "created_at": now,
            "updated_at": now,
        }
        _trim_refresh_jobs()
    _refresh_executor.submit(_run_refresh_job, job_id, request.model_copy())
    return dict(_refresh_jobs[job_id])


@router.get("/refresh/{job_id}")
def refresh_status(job_id: str) -> dict[str, object]:
    with _refresh_jobs_lock:
        job = _refresh_jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="refresh job not found")
        return dict(job)


def _run_refresh_job(job_id: str, request: RefreshRequest) -> None:
    _update_refresh_job(job_id, status="running", current="读取板块列表")
    try:
        payload = _execute_refresh_cycle(
            request,
            on_progress=lambda event: _record_refresh_progress(job_id, event),
            on_state=lambda **changes: _update_refresh_job(job_id, **changes),
        )
        current = "全部周期同步完成" if request.all_periods else "同步完成"
        _update_refresh_job(job_id, status="completed", current=current, result=payload["result"])
    except Exception as exc:
        _update_refresh_job(job_id, status="failed", current="同步失败", error=str(exc)[:240])


def run_periodic_refresh() -> dict[str, object]:
    request = RefreshRequest(
        allow_network=True,
        kind="all",
        max_sectors=100,
        period="5m",
        bar_limit=SYNC_PERIOD_LIMITS["5m"],
        all_periods=True,
    )
    return _execute_refresh_cycle(request)


def _execute_refresh_cycle(
    request: RefreshRequest,
    *,
    on_progress: Callable[[dict[str, object]], None] | None = None,
    on_state: Callable[..., None] | None = None,
) -> dict[str, object]:
    if not request.allow_network:
        raise HTTPException(status_code=400, detail="network refresh requires allow_network=true")
    _validate_period(request.period)
    with _refresh_cycle_lock:
        store = _store(network_enabled=True)
        catalog = store.refresh_catalog()
        candidates = [row for row in catalog if request.kind == "all" or row.get("kind") == request.kind]
        candidates.sort(key=lambda row: float(row.get("change_pct") or -999), reverse=True)
        selected = candidates[: request.max_sectors]
        if on_state is not None:
            on_state(catalog=len(catalog), requested=len(selected))
        period_limits = SYNC_PERIOD_LIMITS.items() if request.all_periods else [(request.period, request.bar_limit)]
        results: dict[str, object] = {}
        for period, limit in period_limits:
            if on_state is not None:
                on_state(current=f"同步 {period}")
            results[period] = store.refresh_many(
                selected,
                period=period,
                limit=limit,
                on_progress=on_progress or (lambda _event: None),
            )
            _clear_scan_cache()
        return {
            "catalog": len(catalog),
            "requested": len(selected),
            "result": results if request.all_periods else results[request.period],
        }


def _record_refresh_progress(job_id: str, event: dict[str, object]) -> None:
    with _refresh_jobs_lock:
        job = _refresh_jobs.get(job_id)
        if job is None:
            return
        if event.get("event") == "planned":
            job["total"] = int(job.get("total") or 0) + int(event.get("total") or 0)
        else:
            job["done"] = int(job.get("done") or 0) + 1
            if event.get("event") == "failed":
                job["failed"] = int(job.get("failed") or 0) + 1
            job["current"] = str(event.get("item") or "")
        job["updated_at"] = datetime.now().isoformat(timespec="seconds")


def _update_refresh_job(job_id: str, **values: object) -> None:
    with _refresh_jobs_lock:
        job = _refresh_jobs.get(job_id)
        if job is None:
            return
        job.update(values)
        job["updated_at"] = datetime.now().isoformat(timespec="seconds")


def _trim_refresh_jobs() -> None:
    if len(_refresh_jobs) <= 20:
        return
    finished = [job_id for job_id, job in _refresh_jobs.items() if job.get("status") in {"completed", "failed"}]
    for job_id in finished[: len(_refresh_jobs) - 20]:
        _refresh_jobs.pop(job_id, None)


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
        raise HTTPException(status_code=400, detail="sector tracker supports 5m/15m/30m/60m/day/week bars")


def _is_stock_symbol(symbol: str) -> bool:
    return len(symbol) == 9 and symbol[:6].isdigit() and symbol[6] == "." and symbol[7:] in {"SH", "SZ", "BJ"}
