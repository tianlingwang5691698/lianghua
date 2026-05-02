from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.research.event_store import load_research_events, summarize_research_events


RESEARCH_PROVIDERS = [
    {
        "id": "cninfo",
        "name": "巨潮资讯",
        "role": "公告主源",
        "enabled": True,
        "priority": 1,
        "status": "planned",
        "note": "公告权威源，后续接入手动刷新写本地缓存。",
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


def refresh_research_cache(symbol: str, path: str | Path, *, enabled: bool, fetch_enabled: bool) -> dict[str, Any]:
    events = load_research_events(path, symbol)
    summary = summarize_research_events(events)
    return {
        "symbol": symbol,
        "enabled": enabled,
        "fetch_enabled": fetch_enabled,
        "status": "cache_ready" if events else "cache_empty",
        "external_fetch_attempted": False,
        "message": "研究抓取默认开启；当前版本先使用本地缓存，外部源适配器下一步接入。",
        "source": summary["source"],
        "news_count": summary["news_count"],
        "notice_count": summary["notice_count"],
        "events": summary["latest"],
    }
