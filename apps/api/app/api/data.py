from datetime import date
import csv
import json
from importlib.util import find_spec
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.services.audit_logger import record_audit_event
from packages.data.akshare_provider import AkShareConfig, AkShareProvider
from packages.data.cache_warmer import warm_symbol_cache, warm_symbol_minute_cache
from packages.data.csv_provider import CsvMarketDataProvider
from packages.data.eastmoney_provider import EastmoneyConfig, EastmoneyProvider
from packages.data.hybrid_provider import HybridMarketDataConfig, HybridMarketDataProvider
from packages.data.qmt_provider import QmtMarketDataConfig, QmtMarketDataProvider
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider
from packages.data.tushare_provider import TushareConfig, TushareProvider

router = APIRouter(prefix="/data", tags=["data"])


class WarmCacheRequest(BaseModel):
    symbol: str
    provider: str | None = None
    allow_network: bool = False
    limit: int = 20000
    period: str = "day"

DEFAULT_A_SHARE_SYMBOLS = [
    "000001.SZ",
    "600519.SH",
    "300750.SZ",
    "601318.SH",
    "000858.SZ",
]

DEFAULT_A_SHARE_NAMES = {
    "000001.SZ": "平安银行",
    "000001.SH": "上证指数",
    "399001.SZ": "深证成指",
    "399006.SZ": "创业板指",
    "000300.SH": "沪深300",
    "000905.SH": "中证500",
    "000852.SH": "中证1000",
    "002050.SZ": "三花智控",
    "002179.SZ": "中航光电",
    "002230.SZ": "科大讯飞",
    "002594.SZ": "比亚迪",
    "002371.SZ": "北方华创",
    "002747.SZ": "埃斯顿",
    "002896.SZ": "中大力德",
    "000625.SZ": "长安汽车",
    "000768.SZ": "中航西飞",
    "000977.SZ": "浪潮信息",
    "300014.SZ": "亿纬锂能",
    "300124.SZ": "汇川技术",
    "300223.SZ": "北京君正",
    "300274.SZ": "阳光电源",
    "300607.SZ": "拓斯达",
    "600519.SH": "贵州茅台",
    "600699.SH": "均胜电子",
    "600760.SH": "中航沈飞",
    "600893.SH": "航发动力",
    "601127.SH": "赛力斯",
    "300750.SZ": "宁德时代",
    "601238.SH": "广汽集团",
    "601318.SH": "中国平安",
    "601689.SH": "拓普集团",
    "601857.SH": "中国石油",
    "601888.SH": "中国中免",
    "601398.SH": "工商银行",
    "601899.SH": "紫金矿业",
    "000858.SZ": "五粮液",
    "603019.SH": "中科曙光",
    "603305.SH": "旭升集团",
    "601138.SH": "工业富联",
    "601633.SH": "长城汽车",
    "688017.SH": "绿的谐波",
    "688111.SH": "金山办公",
    "688169.SH": "石头科技",
    "688322.SH": "奥比中光",
    "688256.SH": "寒武纪",
}

MARKET_MONITOR_GROUPS = [
    {
        "id": "indices",
        "name": "沪深主要指数",
        "mode": "index",
        "code": "INDEX",
        "description": "大盘方向和风格强弱",
        "leaders": ["000001.SH", "399001.SZ", "399006.SZ"],
        "symbols": ["000001.SH", "399001.SZ", "399006.SZ", "000300.SH", "000905.SH", "000852.SH"],
    },
    {
        "id": "ai",
        "name": "AI 算力/应用",
        "mode": "sector",
        "code": "AI",
        "description": "算力、服务器、国产芯片、AI应用",
        "leaders": ["688256.SH", "601138.SH", "603019.SH"],
        "symbols": ["688256.SH", "601138.SH", "603019.SH", "000977.SZ", "002230.SZ", "688111.SH", "002371.SZ", "300223.SZ", "603986.SH", "688041.SH", "300502.SZ"],
    },
    {
        "id": "robotics",
        "name": "机器人",
        "mode": "sector",
        "code": "ROBOT",
        "description": "工业机器人、减速器、执行器、机器视觉",
        "leaders": ["300124.SZ", "688017.SH", "002747.SZ"],
        "symbols": ["300124.SZ", "688017.SH", "002747.SZ", "002896.SZ", "300607.SZ", "688169.SH", "688322.SH", "002008.SZ", "002559.SZ"],
    },
    {
        "id": "defense",
        "name": "军工",
        "mode": "sector",
        "code": "DEF",
        "description": "航空装备、发动机、军工电子",
        "leaders": ["600760.SH", "000768.SZ", "600893.SH"],
        "symbols": ["600760.SH", "000768.SZ", "600893.SH", "002179.SZ", "600150.SH", "002025.SZ"],
    },
    {
        "id": "tesla_ev",
        "name": "特斯拉/电动车链",
        "mode": "sector",
        "code": "TESLA",
        "description": "热管理、底盘、轻量化、智能座舱",
        "leaders": ["601689.SH", "002050.SZ"],
        "symbols": ["601689.SH", "002050.SZ", "603305.SH", "600699.SH"],
    },
    {
        "id": "china_ev_leaders",
        "name": "国内头部电动车",
        "mode": "sector",
        "code": "CN-EV",
        "description": "整车、电池、储能和头部产业链",
        "leaders": ["002594.SZ", "300750.SZ", "601127.SH"],
        "symbols": ["002594.SZ", "300750.SZ", "601127.SH", "000625.SZ", "601633.SH", "300014.SZ", "300274.SZ"],
    },
]


@router.get("/status")
def data_status() -> dict[str, object]:
    akshare_installed = find_spec("akshare") is not None
    real_market_enabled = (
        settings.market_data_provider == "akshare" and settings.akshare_enabled
    ) or (
        settings.market_data_provider == "eastmoney" and settings.eastmoney_enabled
    ) or (
        settings.market_data_provider == "hybrid" and settings.hybrid_market_enabled
    )
    return {
        "provider": settings.market_data_provider,
        "path": settings.market_data_path,
        "live": False,
        "real_market_enabled": real_market_enabled,
        "akshare_enabled": settings.akshare_enabled,
        "akshare_installed": akshare_installed,
        "eastmoney_enabled": settings.eastmoney_enabled,
        "hybrid_market_enabled": settings.hybrid_market_enabled,
        "market_data_live_quote_enabled": settings.market_data_live_quote_enabled,
        "market_data_live_quote_timeout": settings.market_data_live_quote_timeout,
        "ready_for_real_market": real_market_enabled and (akshare_installed if settings.market_data_provider == "akshare" else True),
        "tushare_enabled": settings.tushare_enabled,
        "tushare_token_set": bool(settings.tushare_token),
    }


@router.get("/providers")
def providers() -> list[dict[str, object]]:
    akshare_installed = find_spec("akshare") is not None
    return [
        {
            "id": "hybrid",
            "name": "Hybrid",
            "role": "混合行情编排",
            "stability": "medium",
            "priority": 1,
            "realtime_fit": "quote",
            "active": settings.market_data_provider == "hybrid",
            "enabled": settings.hybrid_market_enabled,
            "configured": settings.eastmoney_enabled or settings.akshare_enabled or settings.tushare_enabled,
            "note": "东方财富实时报价优先，历史/分钟按已启用源降级，最终仍回落本地缓存。",
        },
        {
            "id": "akshare",
            "name": "AkShare",
            "role": "免费验证/备用源",
            "stability": "medium",
            "priority": 3,
            "realtime_fit": "backup",
            "active": settings.market_data_provider == "akshare",
            "enabled": settings.akshare_enabled,
            "configured": akshare_installed,
            "note": "无账号门槛，但接口受上游网页变化影响，适合验证和缓存兜底。",
        },
        {
            "id": "eastmoney",
            "name": "Eastmoney",
            "role": "直连行情源",
            "stability": "medium",
            "priority": 2,
            "realtime_fit": "quote",
            "active": settings.market_data_provider == "eastmoney",
            "enabled": settings.eastmoney_enabled,
            "configured": True,
            "note": "直连东方财富 K 线接口，减少 AkShare 包装层；仍受本机网络/代理影响。",
        },
        {
            "id": "tencent",
            "name": "Tencent",
            "role": "行情/K线备用源",
            "stability": "medium",
            "priority": 2,
            "realtime_fit": "quote",
            "active": False,
            "enabled": settings.market_data_live_quote_enabled,
            "configured": True,
            "note": "腾讯行情用于报价和日 K 线备用缓存，适合东方财富/AkShare 被本机代理阻断时兜底。",
        },
        {
            "id": "tushare",
            "name": "Tushare Pro",
            "role": "研究/回测主数据源",
            "stability": "high",
            "priority": 3,
            "realtime_fit": "research",
            "active": settings.market_data_provider == "tushare",
            "enabled": settings.tushare_enabled,
            "configured": bool(settings.tushare_token),
            "note": "有积分和频率控制，适合日线、财务、基础数据和研究回测。",
        },
        {
            "id": "qmt",
            "name": "QMT / xtquant",
            "role": "模拟/实盘行情源",
            "stability": "high",
            "priority": 1,
            "realtime_fit": "primary",
            "active": False,
            "enabled": settings.qmt_enabled,
            "configured": bool(settings.qmt_account_id and settings.qmt_client_path),
            "note": "依赖券商 QMT 客户端，适合交易时行情、账户、委托和成交同步。",
        },
        {
            "id": "joinquant",
            "name": "JoinQuant",
            "role": "研究/回测平台源",
            "stability": "high",
            "priority": 5,
            "realtime_fit": "research",
            "active": False,
            "enabled": False,
            "configured": False,
            "note": "适合研究、因子、历史行情和回测环境，接入方式不同于本地券商通道。",
        },
    ]


@router.get("/capabilities")
def data_capabilities() -> list[dict[str, object]]:
    provider_rows = {row["id"]: row for row in providers()}
    return [
        {
            "id": "hybrid",
            "name": "Hybrid",
            "status": _provider_status(provider_rows["hybrid"]),
            "available": ["东方财富实时报价", "已启用源日K/分钟K", "本地缓存兜底"],
            "not_connected": ["真实账户/委托/成交", "券商五档/Level-2"],
            "use_for": "当前面板默认真实行情编排层",
        },
        {
            "id": "akshare",
            "name": "AkShare",
            "status": _provider_status(provider_rows["akshare"]),
            "available": ["A股日K", "A股分钟K", "指数/个股历史行情"],
            "not_connected": ["稳定实时盘口", "真实五档/Level-2", "账户/委托/成交"],
            "use_for": "验证、补缓存、备用行情源",
        },
        {
            "id": "eastmoney",
            "name": "Eastmoney",
            "status": _provider_status(provider_rows["eastmoney"]),
            "available": ["A股日K", "A股分钟K", "指数/个股历史行情"],
            "not_connected": ["账户/委托/成交", "券商五档/Level-2"],
            "use_for": "直连行情、补缓存、AkShare 替代源",
        },
        {
            "id": "tushare",
            "name": "Tushare Pro",
            "status": _provider_status(provider_rows["tushare"]),
            "available": ["日线历史行情", "财务数据", "基础资料"],
            "not_connected": ["交易时实时行情", "五档盘口", "账户/委托/成交"],
            "use_for": "研究、回测、财务因子",
        },
        {
            "id": "qmt",
            "name": "QMT / xtquant",
            "status": _provider_status(provider_rows["qmt"]),
            "available": ["未来接入：实时行情", "未来接入：账户查询", "未来接入：委托/成交同步"],
            "not_connected": ["当前 Mac 环境未连接 QMT", "当前未开启 QMT 交易执行", "真实五档未接入"],
            "use_for": "QMT模拟盘、后续小资金实盘前置通道",
        },
    ]


@router.get("/providers/diagnostics")
def provider_diagnostics(symbol: str = "000001.SZ") -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for provider_name in ["hybrid", "eastmoney", "akshare", "tushare", "qmt"]:
        provider = _provider_by_name(provider_name, force_enabled=True)
        try:
            if isinstance(provider, HybridMarketDataProvider):
                result = provider.diagnostics(symbol)
            elif isinstance(provider, EastmoneyProvider):
                result = provider.diagnostics(symbol)
            elif isinstance(provider, AkShareProvider):
                result = {"status": "ok", "rows": len(provider.get_bars(symbol, limit_start_date(), date.today())[-1:])}
            elif isinstance(provider, TushareProvider):
                result = {"status": "disabled" if not settings.tushare_enabled else "not_checked", "message": "Tushare requires token and quota"}
            else:
                result = {"status": "disabled" if not settings.qmt_enabled else "not_checked", "message": "QMT requires local client"}
        except Exception as exc:
            result = {"status": "failed", "error_type": exc.__class__.__name__, "message": str(exc)[:240]}
        rows.append({"provider": provider_name, **result})
    return rows


@router.get("/bars")
def bars(
    symbol: str = "000001.SZ",
    start: date | None = None,
    end: date | None = None,
    limit: int = 60,
    period: str = "day",
) -> list[dict[str, object]]:
    safe_limit = min(max(limit, 1), 20000)
    provider = _market_data_provider()
    normalized_period = period.lower()
    cache_key = _cache_key(symbol, normalized_period)
    cached_rows = _read_usable_cache(symbol, normalized_period, safe_limit)
    sector_rows = _read_sector_tracker_cache(symbol, normalized_period, safe_limit)
    if sector_rows:
        return sector_rows
    if settings.market_data_provider == "hybrid" and cached_rows and not _minute_cache_too_short(normalized_period, cached_rows):
        return cached_rows
    if settings.market_data_provider == "hybrid" and normalized_period in {"week", "month", "year"}:
        fallback_rows = _fallback_bars(symbol, normalized_period, safe_limit)
        if fallback_rows:
            return fallback_rows
    try:
        rows = _bars(symbol, start, end, safe_limit, normalized_period, provider)
        if rows:
            _write_cache(cache_key, rows)
        return rows or _read_usable_cache(symbol, normalized_period, safe_limit) or _fallback_bars(symbol, normalized_period, safe_limit)
    except Exception:
        return _read_usable_cache(symbol, normalized_period, safe_limit) or _fallback_bars(symbol, normalized_period, safe_limit)


def _minute_cache_too_short(period: str, rows: list[dict[str, object]]) -> bool:
    return period in {"1m", "5m", "15m", "30m", "60m"} and len(rows) < 480


@router.get("/bars/quality")
def bars_quality(
    symbol: str = "000001.SZ",
    period: str = "day",
) -> dict[str, object]:
    normalized_period = period.lower()
    rows = _read_cache(_cache_key(symbol, normalized_period), 20000)
    first = rows[0] if rows else {}
    latest = rows[-1] if rows else {}
    issues = _data_quality_issues(rows, normalized_period)
    severity = "danger" if any(row["level"] == "danger" for row in issues) else "warning" if issues else "ok"
    return {
        "symbol": _format_symbol(symbol),
        "period": normalized_period,
        "provider": settings.market_data_provider,
        "source": "cache" if rows else "none",
        "severity": severity,
        "rows": len(rows),
        "first_date": first.get("trade_date"),
        "latest_date": latest.get("trade_date"),
        "issues": issues,
    }


def _bars(symbol: str, start: date | None, end: date | None, safe_limit: int, period: str, provider) -> list[dict[str, object]]:
    minute_periods = {"1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}
    if hasattr(provider, "get_minute_bars") and period in minute_periods:
        return provider.get_minute_bars(symbol=symbol, period=minute_periods[period], limit=safe_limit)

    period_method = getattr(provider, "get_period_bars", None)
    if period in {"week", "month"} and callable(period_method):
        rows = period_method(symbol=symbol, period=period, limit=safe_limit, start=start, end=end)
    else:
        rows = provider.get_bars(symbol=symbol, start=start, end=end)
    if period in {"week", "month", "year"} and not (period in {"week", "month"} and callable(period_method)):
        rows = _aggregate_bars(rows, period)

    return [
        {
            "symbol": row.symbol,
            "trade_date": row.trade_date.isoformat(),
            "open": row.open,
            "high": row.high,
            "low": row.low,
            "close": row.close,
            "volume": row.volume,
            "amount": row.amount,
        }
        for row in rows
    ][-safe_limit:]


@router.get("/symbols")
def symbols() -> list[dict[str, str]]:
    if _network_provider_enabled(settings.market_data_provider):
        return [{"symbol": symbol, "name": symbol_name(symbol), "source": settings.market_data_provider} for symbol in DEFAULT_A_SHARE_SYMBOLS]
    if settings.market_data_provider != "csv":
        return []
    rows: list[dict[str, str]] = []
    for path in sorted(Path(settings.market_data_path).glob("*.csv")):
        symbol = _read_csv_symbol(path) or _format_symbol(path.stem)
        rows.append({"symbol": symbol, "name": symbol_name(symbol), "source": "csv"})
    return rows


@router.get("/market-monitor")
def market_monitor() -> list[dict[str, object]]:
    monitor_symbols = [symbol for group in MARKET_MONITOR_GROUPS for symbol in group["symbols"]]
    quote_map = _monitor_quote_map(monitor_symbols)
    return [
        {
            "id": group["id"],
            "name": group["name"],
            "mode": group["mode"],
            "code": group["code"],
            "description": group["description"],
            "symbols": [
                {
                    "symbol": symbol,
                    "name": symbol_name(symbol),
                    "source": settings.market_data_provider,
                    "leader": symbol in group["leaders"],
                    "quote": quote_map.get(symbol, _empty_quote()),
                }
                for symbol in group["symbols"]
            ],
        }
        for group in MARKET_MONITOR_GROUPS
    ]


@router.get("/quote")
def quote(symbol: str = "000001.SZ", live: bool = False) -> dict[str, object]:
    formatted_symbol = _format_symbol(symbol.upper())
    if live:
        live_quote = _live_symbol_quote(formatted_symbol)
        if live_quote:
            return {**live_quote, "symbol": formatted_symbol, "live_attempted": True, "live_ok": True}
    cached_quote = _symbol_quote(formatted_symbol)
    return {**cached_quote, "symbol": formatted_symbol, "live_attempted": live, "live_ok": False}


@router.get("/cache/status")
def cache_status() -> dict[str, object]:
    symbols = _monitor_symbols()
    rows = [_cache_symbol_status(symbol) for symbol in symbols]
    ready = sum(1 for row in rows if row["cached"])
    return {
        "path": settings.market_data_cache_path,
        "total": len(rows),
        "ready": ready,
        "missing": len(rows) - ready,
        "symbols": rows,
    }


@router.post("/cache/warm")
def warm_cache(request: WarmCacheRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    provider_name = request.provider or settings.market_data_provider
    symbol = _format_symbol(request.symbol.upper())
    period = request.period.lower()
    if provider_name in {"akshare", "eastmoney", "tencent", "tushare", "hybrid"} and not request.allow_network:
        raise HTTPException(status_code=400, detail="allow_network required")
    provider = _provider_by_name(provider_name, force_enabled=True)
    try:
        safe_limit = min(max(request.limit, 1), 20000)
        if period in {"1m", "5m", "15m", "30m", "60m"}:
            if not hasattr(provider, "get_minute_bars"):
                raise RuntimeError(f"provider does not support minute period {period}")
            result = warm_symbol_minute_cache(provider, symbol, settings.market_data_cache_path, period=period, limit=safe_limit)
        else:
            result = warm_symbol_cache(
                provider,
                symbol,
                settings.market_data_cache_path,
                limit=safe_limit,
                period=period,
            )
        if int(result.get("rows", 0)) <= 0:
            raise RuntimeError("provider returned no bars")
    except Exception as exc:
        record_audit_event(
            db,
            action="market_cache_warm_failed",
            target_type="market_data",
            target_id=symbol,
            detail=f"provider={provider_name}; period={period}; error_type={exc.__class__.__name__}; message={str(exc)[:160]}",
        )
        db.commit()
        raise HTTPException(
            status_code=502,
            detail={
                "status": "failed",
                "provider": provider_name,
                "symbol": symbol,
                "error_type": exc.__class__.__name__,
                "message": str(exc)[:240],
            },
        ) from exc
    record_audit_event(
        db,
        action="market_cache_warm_completed",
        target_type="market_data",
        target_id=symbol,
        detail=f"provider={provider_name}; period={period}; rows={result['rows']}; start={result['start']}; end={result['end']}",
    )
    db.commit()
    return {"status": "ok", "provider": provider_name, "result": result}


def symbol_name(symbol: str) -> str:
    return DEFAULT_A_SHARE_NAMES.get(_format_symbol(symbol), _format_symbol(symbol))


def _provider_status(row: dict[str, object]) -> str:
    if row["active"] and row["enabled"] and row["configured"]:
        return "active"
    if row["enabled"] and row["configured"]:
        return "ready"
    if row["enabled"]:
        return "enabled_not_configured"
    return "disabled"


def _market_data_provider():
    return _provider_by_name(settings.market_data_provider)


def _provider_by_name(name: str, force_enabled: bool = False):
    if name == "hybrid":
        eastmoney = EastmoneyProvider(EastmoneyConfig(enabled=settings.eastmoney_enabled or force_enabled, adjust=settings.eastmoney_adjust))
        akshare = AkShareProvider(AkShareConfig(enabled=settings.akshare_enabled or force_enabled, adjust=settings.akshare_adjust))
        tushare = TushareProvider(TushareConfig(token=settings.tushare_token, enabled=settings.tushare_enabled or force_enabled))
        tencent = TencentQuoteProvider(TencentQuoteConfig(enabled=settings.market_data_live_quote_enabled or force_enabled))
        return HybridMarketDataProvider(
            HybridMarketDataConfig(enabled=settings.hybrid_market_enabled or force_enabled),
            daily_providers=[tushare, tencent, akshare, eastmoney],
            minute_providers=[tencent, eastmoney, akshare],
            quote_provider=eastmoney,
        )
    if name == "akshare":
        return AkShareProvider(AkShareConfig(enabled=settings.akshare_enabled or force_enabled, adjust=settings.akshare_adjust))
    if name == "eastmoney":
        return EastmoneyProvider(EastmoneyConfig(enabled=settings.eastmoney_enabled or force_enabled, adjust=settings.eastmoney_adjust))
    if name == "tushare":
        return TushareProvider(TushareConfig(token=settings.tushare_token, enabled=settings.tushare_enabled or force_enabled))
    if name == "tencent":
        return TencentQuoteProvider(TencentQuoteConfig(enabled=settings.market_data_live_quote_enabled or force_enabled))
    if name == "qmt":
        return QmtMarketDataProvider(
            QmtMarketDataConfig(
                account_id=settings.qmt_account_id,
                client_path=settings.qmt_client_path,
                enabled=settings.qmt_enabled,
            )
        )
    return CsvMarketDataProvider(settings.market_data_path)


def _network_provider_enabled(name: str) -> bool:
    if name == "akshare":
        return settings.akshare_enabled
    if name == "eastmoney":
        return settings.eastmoney_enabled
    if name == "hybrid":
        return settings.hybrid_market_enabled
    return False


def limit_start_date() -> date:
    return date(1990, 1, 1)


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


def _aggregate_bars(rows, period: str):
    buckets = {}
    order: list[object] = []
    for row in rows:
        key = _period_key(row.trade_date, period)
        if key not in buckets:
            order.append(key)
            buckets[key] = {
                "symbol": row.symbol,
                "trade_date": row.trade_date,
                "open": row.open,
                "high": row.high,
                "low": row.low,
                "close": row.close,
                "volume": row.volume,
                "amount": row.amount,
            }
            continue
        bucket = buckets[key]
        bucket["trade_date"] = row.trade_date
        bucket["high"] = max(bucket["high"], row.high)
        bucket["low"] = min(bucket["low"], row.low)
        bucket["close"] = row.close
        bucket["volume"] += row.volume
        bucket["amount"] = _sum_optional_amount(bucket.get("amount"), row.amount)

    from packages.core.entities import Bar

    return [Bar(**buckets[key]) for key in order]


def _fallback_bars(symbol: str, period: str, safe_limit: int) -> list[dict[str, object]]:
    if period in {"week", "month", "year"}:
        return _fallback_aggregate_from_day(symbol, period, safe_limit)
    return []


def _fallback_aggregate_from_day(symbol: str, period: str, safe_limit: int) -> list[dict[str, object]]:
    rows = _read_usable_cache(symbol, "day", 20000)
    if not rows:
        return []
    aggregated: dict[object, dict[str, object]] = {}
    order: list[object] = []
    for row in rows:
        trade_date = date.fromisoformat(str(row["trade_date"])[:10])
        key = _period_key(trade_date, period)
        if key not in aggregated:
            order.append(key)
            aggregated[key] = {**row, "trade_date": trade_date.isoformat()}
            continue
        bucket = aggregated[key]
        bucket["trade_date"] = trade_date.isoformat()
        bucket["high"] = max(float(bucket["high"]), float(row["high"]))
        bucket["low"] = min(float(bucket["low"]), float(row["low"]))
        bucket["close"] = row["close"]
        bucket["volume"] = int(float(bucket.get("volume", 0))) + int(float(row.get("volume", 0)))
        bucket["amount"] = _sum_optional_amount(bucket.get("amount"), row.get("amount"))
    return [aggregated[key] for key in order][-safe_limit:]


def _sum_optional_amount(left: object, right: object) -> float | None:
    values = [float(value) for value in (left, right) if value is not None]
    return sum(values) if values else None


def _period_key(value: date, period: str):
    if period == "week":
        iso = value.isocalendar()
        return iso.year, iso.week
    if period == "month":
        return value.year, value.month
    return value.year


def _cache_key(symbol: str, period: str) -> str:
    return f"{symbol.upper().replace('.', '_')}_{period}.json"


def _cache_path(cache_key: str) -> Path:
    return Path(settings.market_data_cache_path) / cache_key


def _write_cache(cache_key: str, rows: list[dict[str, object]]) -> None:
    path = _cache_path(cache_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def _read_cache(cache_key: str, safe_limit: int) -> list[dict[str, object]]:
    path = _cache_path(cache_key)
    if not path.exists():
        return []
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return rows[-safe_limit:] if isinstance(rows, list) else []


def _read_usable_cache(symbol: str, period: str, safe_limit: int) -> list[dict[str, object]]:
    full_rows = _read_cache(_cache_key(symbol, period), 20000)
    rows = full_rows[-safe_limit:]
    if _is_invalid_real_market_cache(symbol, period, full_rows):
        return []
    return rows


def _read_sector_tracker_cache(symbol: str, period: str, safe_limit: int) -> list[dict[str, object]]:
    if period not in {"1m", "5m", "15m", "30m", "60m", "day"}:
        return []
    market_cache = Path(settings.market_data_cache_path)
    path = market_cache.parent / "sector_tracker" / "members" / _cache_key(symbol, period)
    if not path.exists():
        return []
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return rows[-safe_limit:] if isinstance(rows, list) else []


def _merge_cached_rows(
    general_rows: list[dict[str, object]],
    sector_rows: list[dict[str, object]],
    safe_limit: int,
) -> list[dict[str, object]]:
    by_time = {str(row.get("trade_date") or ""): row for row in general_rows}
    by_time.update({str(row.get("trade_date") or ""): row for row in sector_rows})
    return [by_time[key] for key in sorted(key for key in by_time if key)][-safe_limit:]


def _is_invalid_real_market_cache(symbol: str, period: str, rows: list[dict[str, object]]) -> bool:
    if settings.market_data_provider not in {"akshare", "eastmoney", "hybrid"}:
        return False
    if period != "day" or not rows:
        return False
    if len(rows) >= 120:
        return False
    latest_year = str(rows[-1].get("trade_date", ""))[:4]
    return latest_year >= "2026" and _format_symbol(symbol) in _monitor_symbols()


def _monitor_symbols() -> list[str]:
    rows = list(DEFAULT_A_SHARE_SYMBOLS)
    for group in MARKET_MONITOR_GROUPS:
        rows.extend(group["symbols"])
    return list(dict.fromkeys(rows))


def _cache_symbol_status(symbol: str) -> dict[str, object]:
    full_rows = _read_usable_cache(symbol, "day", 20000)
    rows = full_rows[-1:]
    first = full_rows[0] if full_rows else {}
    latest = rows[-1] if rows else {}
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "cached": bool(rows),
        "rows": len(full_rows),
        "first_date": first.get("trade_date"),
        "latest_date": latest.get("trade_date"),
        "latest_close": latest.get("close"),
    }


def _symbol_quote(symbol: str) -> dict[str, object]:
    quote = _cached_symbol_quote(symbol)
    if quote["source"] != "none":
        return quote
    if settings.market_data_live_quote_enabled:
        live_quote = _live_symbol_quote(symbol)
        if live_quote:
            return live_quote
    return quote


def _cached_symbol_quote(symbol: str) -> dict[str, object]:
    rows = _read_usable_cache(symbol, "day", 2)
    quote_source = "cache" if rows else "none"
    if not rows and settings.market_data_provider == "csv":
        try:
            rows = [
                {
                    "close": row.close,
                    "volume": row.volume,
                    "trade_date": row.trade_date.isoformat(),
                }
                for row in CsvMarketDataProvider(settings.market_data_path).get_bars(symbol=symbol)
            ][-2:]
            quote_source = settings.market_data_provider if rows else "none"
        except Exception:
            rows = []
    if not rows:
        return _empty_quote()

    latest = float(rows[-1]["close"])
    previous = float(rows[-2]["close"]) if len(rows) > 1 else latest
    change_pct = (latest - previous) / previous if previous else 0
    return {
        "latest": latest,
        "change_pct": change_pct,
        "volume": int(float(rows[-1].get("volume", 0))),
        "source": quote_source,
        "latest_date": rows[-1].get("trade_date"),
    }


def _monitor_quote_map(symbols: list[str]) -> dict[str, dict[str, object]]:
    unique_symbols = list(dict.fromkeys(symbols))
    output = {symbol: _cached_symbol_quote(symbol) for symbol in unique_symbols}
    if not settings.market_data_live_quote_enabled:
        return output
    missing = [symbol for symbol, quote in output.items() if quote["source"] == "none"]
    if not missing:
        return output
    for symbol, quote in _live_symbol_quotes(missing).items():
        output[symbol] = quote
    return output


def _live_symbol_quotes(symbols: list[str]) -> dict[str, dict[str, object]]:
    if settings.market_data_provider not in {"eastmoney", "hybrid"}:
        return {}
    provider = TencentQuoteProvider(
        TencentQuoteConfig(
            enabled=settings.eastmoney_enabled or settings.hybrid_market_enabled,
            timeout=settings.market_data_live_quote_timeout,
        )
    )
    try:
        quotes = provider.get_quotes(symbols)
    except Exception:
        return {}
    source_prefix = "hybrid:" if settings.market_data_provider == "hybrid" else ""
    return {symbol: {**quote, "source": f"{source_prefix}{quote.get('source', 'tencent')}"} for symbol, quote in quotes.items()}


def _live_symbol_quote(symbol: str) -> dict[str, object]:
    if settings.market_data_provider not in {"eastmoney", "hybrid"}:
        return {}
    quote = _live_symbol_quotes([symbol]).get(_format_symbol(symbol), {})
    if not quote or quote.get("latest") is None:
        return {}
    return {
        "latest": quote.get("latest"),
        "change_pct": quote.get("change_pct"),
        "volume": quote.get("volume"),
        "source": quote.get("source", "tencent"),
        "latest_date": quote.get("latest_date"),
    }


def _empty_quote() -> dict[str, object]:
    return {"latest": None, "change_pct": None, "volume": None, "source": "none", "latest_date": None}


def _data_quality_issues(rows: list[dict[str, object]], period: str) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    if not rows:
        issues.append({"level": "danger", "code": "no_cache", "message": "当前周期没有本地缓存，K线可能为空。"})
    if settings.market_data_provider == "akshare" and not settings.akshare_enabled:
        issues.append({"level": "danger", "code": "akshare_disabled", "message": "AkShare 未启用，无法刷新真实行情。"})
    if settings.market_data_provider == "eastmoney" and not settings.eastmoney_enabled:
        issues.append({"level": "danger", "code": "eastmoney_disabled", "message": "Eastmoney 未启用，无法刷新真实行情。"})
    if settings.market_data_provider == "hybrid" and not settings.hybrid_market_enabled:
        issues.append({"level": "danger", "code": "hybrid_disabled", "message": "Hybrid 未启用，无法编排真实行情。"})
    if settings.market_data_provider == "akshare" and find_spec("akshare") is None:
        issues.append({"level": "danger", "code": "akshare_missing", "message": "AkShare Python 包未安装。"})
    if period in {"1m", "5m", "15m", "30m", "60m"}:
        issues.append({"level": "warning", "code": "minute_window", "message": "分钟K通常只保留近期窗口，不能代表完整历史。"})
    if period in {"day", "week", "month", "year"} and 0 < len(rows) < 500:
        issues.append({"level": "warning", "code": "short_history", "message": "当前K线数量偏少，可能仍在使用旧缓存或历史未拉全。"})
    if settings.market_data_provider in {"akshare", "eastmoney", "hybrid"} and rows:
        issues.append({"level": "warning", "code": "cache_fallback_possible", "message": "外部行情失败时会回落到缓存；如日期未更新，请刷新全历史缓存。"})
    return issues
