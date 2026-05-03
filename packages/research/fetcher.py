from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.research.cninfo_fetcher import fetch_cninfo_announcements
from packages.research.eastmoney_news_fetcher import fetch_eastmoney_news


RESEARCH_PROVIDERS = [
    {
        "id": "cninfo",
        "name": "巨潮资讯",
        "role": "公告主源",
        "enabled": True,
        "priority": 1,
        "status": "active",
        "note": "公告权威源，手动刷新时写入 SQLite 研究缓存。",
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
        "note": "通过 AkShare 包装东方财富个股新闻，手动刷新写入 SQLite 研究缓存。",
    },
]


def research_fetch_status(*, enabled: bool, fetch_enabled: bool, timeout: float, path: str | Path) -> dict[str, Any]:
    return {
        "enabled": enabled,
        "fetch_enabled": fetch_enabled,
        "timeout": timeout,
        "cache_path": "sqlite:research_events",
        "seed_path": str(path),
        "read_model": "sqlite_cache_first",
        "providers": RESEARCH_PROVIDERS,
    }


def fetch_research_sources(symbol: str, *, timeout: float) -> tuple[list[Any], list[dict[str, Any]]]:
    return _fetch_all_sources(symbol, timeout=timeout)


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
