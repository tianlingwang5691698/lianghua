from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.research.cninfo_fetcher import fetch_cninfo_announcements
from packages.research.event_store import load_research_events, merge_research_events, summarize_research_events


RESEARCH_PROVIDERS = [
    {
        "id": "cninfo",
        "name": "巨潮资讯",
        "role": "公告主源",
        "enabled": True,
        "priority": 1,
        "status": "active",
        "note": "公告权威源，手动刷新时写入本地研究缓存。",
    },
    {
        "id": "sse",
        "name": "上交所",
        "role": "沪市公告主源",
        "enabled": True,
        "priority": 1,
        "status": "planned",
        "note": "交易所法定披露源，后续按证券代码补全公告。",
    },
    {
        "id": "szse",
        "name": "深交所",
        "role": "深市公告主源",
        "enabled": True,
        "priority": 1,
        "status": "planned",
        "note": "交易所法定披露源，后续按证券代码补全公告。",
    },
    {
        "id": "eastmoney",
        "name": "东方财富",
        "role": "新闻补充源",
        "enabled": True,
        "priority": 2,
        "status": "planned",
        "note": "覆盖快但非唯一主源，适合新闻补充和交叉验证。",
    },
]


def research_fetch_status(*, enabled: bool, fetch_enabled: bool, timeout: float, path: str | Path) -> dict[str, Any]:
    return {
        "enabled": enabled,
        "fetch_enabled": fetch_enabled,
        "timeout": timeout,
        "cache_path": str(path),
        "read_model": "cache_first",
        "providers": RESEARCH_PROVIDERS,
    }


def refresh_research_cache(
    symbol: str,
    path: str | Path,
    *,
    enabled: bool,
    fetch_enabled: bool,
    timeout: float = 3.0,
) -> dict[str, Any]:
    fetch_error = ""
    fetched = 0
    merge_result: dict[str, Any] | None = None
    if enabled and fetch_enabled:
        try:
            events = fetch_cninfo_announcements(symbol, timeout=timeout)
            fetched = len(events)
            if events:
                merge_result = merge_research_events(path, events)
        except Exception as exc:  # noqa: BLE001 - refresh must degrade to cache.
            fetch_error = f"{type(exc).__name__}: {exc}"
    events = load_research_events(path, symbol)
    summary = summarize_research_events(events)
    return {
        "symbol": symbol,
        "enabled": enabled,
        "fetch_enabled": fetch_enabled,
        "status": "cache_ready" if events else "cache_empty",
        "external_fetch_attempted": enabled and fetch_enabled,
        "external_fetch_ok": bool(fetched) and not fetch_error,
        "external_fetch_error": fetch_error,
        "fetched": fetched,
        "merged": merge_result,
        "message": _refresh_message(fetched=fetched, fetch_error=fetch_error, cached=len(events)),
        "source": summary["source"],
        "news_count": summary["news_count"],
        "notice_count": summary["notice_count"],
        "events": summary["latest"],
    }


def _refresh_message(*, fetched: int, fetch_error: str, cached: int) -> str:
    if fetched:
        return f"巨潮公告刷新成功，新增/更新 {fetched} 条，当前缓存 {cached} 条。"
    if fetch_error:
        return f"巨潮公告刷新失败，已降级读取本地缓存；当前缓存 {cached} 条。"
    return f"巨潮暂无新公告，当前缓存 {cached} 条。"
