from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ResearchEvent:
    symbol: str
    type: str
    source: str
    title: str
    summary: str
    published_at: str
    sentiment: float
    impact: float


def load_research_events(path: str | Path, symbol: str) -> list[ResearchEvent]:
    source_path = Path(path)
    if not source_path.exists():
        return []
    payload = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        return []
    rows = [_parse_event(row) for row in payload if isinstance(row, dict)]
    return sorted(
        [row for row in rows if row is not None and row.symbol == symbol],
        key=lambda row: row.published_at,
        reverse=True,
    )


def load_all_research_events(path: str | Path) -> list[ResearchEvent]:
    source_path = Path(path)
    if not source_path.exists():
        return []
    payload = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        return []
    return [row for row in (_parse_event(item) for item in payload if isinstance(item, dict)) if row is not None]


def merge_research_events(path: str | Path, events: list[ResearchEvent]) -> dict[str, Any]:
    source_path = Path(path)
    source_path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_all_research_events(source_path)
    rows = {event_key(event): event for event in existing}
    before = len(rows)
    for event in events:
        rows[event_key(event)] = event
    merged = sorted(rows.values(), key=lambda row: row.published_at, reverse=True)
    source_path.write_text(
        json.dumps([event.__dict__ for event in merged], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"before": before, "after": len(merged), "added": max(0, len(merged) - before), "path": str(source_path)}


def summarize_research_events(events: list[ResearchEvent]) -> dict[str, Any]:
    news = [event for event in events if event.type == "news"]
    notices = [event for event in events if event.type == "notice"]
    return {
        "news_sentiment": _weighted_sentiment(news),
        "notice_sentiment": _weighted_sentiment(notices),
        "news_count": len(news),
        "notice_count": len(notices),
        "latest": [event.__dict__ for event in events[:5]],
        "source": "local_research_cache" if events else "empty_local_research_cache",
    }


def event_key(event: ResearchEvent) -> tuple[str, str, str, str, str]:
    return (event.symbol, event.type, event.source, event.published_at, event.title)


def _parse_event(row: dict[str, object]) -> ResearchEvent | None:
    try:
        published_at = _normalize_date(str(row["published_at"]))
        return ResearchEvent(
            symbol=str(row["symbol"]).upper(),
            type=str(row["type"]).lower(),
            source=str(row.get("source", "unknown")),
            title=str(row["title"]),
            summary=str(row.get("summary", "")),
            published_at=published_at,
            sentiment=_bounded_float(row.get("sentiment", 0), -1, 1),
            impact=_bounded_float(row.get("impact", 1), 0, 1),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _weighted_sentiment(events: list[ResearchEvent]) -> float | None:
    if not events:
        return None
    total_impact = sum(max(event.impact, 0.01) for event in events)
    return sum(event.sentiment * max(event.impact, 0.01) for event in events) / total_impact


def _bounded_float(value: object, min_value: float, max_value: float) -> float:
    parsed = float(value)
    return min(max(parsed, min_value), max_value)


def _normalize_date(value: str) -> str:
    if "T" in value:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    return date.fromisoformat(value[:10]).isoformat()
