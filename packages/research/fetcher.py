from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.research.cninfo_fetcher import fetch_cninfo_announcements
from packages.research.eastmoney_news_fetcher import fetch_eastmoney_news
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
        "status": "active",
        "note": "通过 AkShare 包装东方财富个股新闻，手动刷新写入本地研究缓存。",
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
    provider_results: list[dict[str, Any]] = []
    fetched = 0
    merge_result: dict[str, Any] | None = None
    if enabled and fetch_enabled:
        events, provider_results = _fetch_all_sources(symbol, timeout=timeout)
        fetched = len(events)
        if events:
            merge_result = merge_research_events(path, events)
    events = load_research_events(path, symbol)
    summary = summarize_research_events(events)
    return {
        "symbol": symbol,
        "enabled": enabled,
        "fetch_enabled": fetch_enabled,
        "status": "cache_ready" if events else "cache_empty",
        "external_fetch_attempted": enabled and fetch_enabled,
        "external_fetch_ok": any(bool(row["ok"]) for row in provider_results),
        "external_fetch_error": "; ".join(str(row["error"]) for row in provider_results if row["error"]),
        "fetched": fetched,
        "merged": merge_result,
        "providers": provider_results,
        "message": _refresh_message(fetched=fetched, provider_results=provider_results, cached=len(events)),
        "source": summary["source"],
        "news_count": summary["news_count"],
        "notice_count": summary["notice_count"],
        "events": summary["latest"],
    }


def _fetch_all_sources(symbol: str, *, timeout: float) -> tuple[list[Any], list[dict[str, Any]]]:
    events: list[Any] = []
    results: list[dict[str, Any]] = []
    for provider, fetcher in (
        ("cninfo", lambda: fetch_cninfo_announcements(symbol, timeout=timeout)),
        ("eastmoney", lambda: fetch_eastmoney_news(symbol, timeout=timeout)),
    ):
        try:
            rows = fetcher()
            events.extend(rows)
            results.append({"provider": provider, "ok": True, "fetched": len(rows), "error": ""})
        except Exception as exc:  # noqa: BLE001 - each provider degrades independently.
            results.append({"provider": provider, "ok": False, "fetched": 0, "error": f"{type(exc).__name__}: {exc}"})
    return events, results


def _refresh_message(*, fetched: int, provider_results: list[dict[str, Any]], cached: int) -> str:
    if fetched:
        return f"研究刷新完成，拉取 {fetched} 条，当前缓存 {cached} 条。"
    if any(row["error"] for row in provider_results):
        return f"研究刷新失败，已降级读取本地缓存；当前缓存 {cached} 条。"
    return f"暂无新新闻/公告，当前缓存 {cached} 条。"
