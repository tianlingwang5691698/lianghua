from __future__ import annotations

from datetime import date, datetime
from typing import Any

from packages.research.event_store import ResearchEvent


def fetch_eastmoney_news(symbol: str, *, timeout: float, limit: int = 10) -> list[ResearchEvent]:
    # AkShare wraps Eastmoney search API and keeps the volatile URL shape isolated.
    import akshare as ak  # type: ignore[import-untyped]

    rows = ak.stock_news_em(symbol=symbol.split(".")[0]).head(max(1, min(limit, 20)))
    events: list[ResearchEvent] = []
    for row in rows.to_dict("records"):
        events.append(_to_event(symbol, row))
    return events


def _to_event(symbol: str, row: dict[str, Any]) -> ResearchEvent:
    title = _clean(str(row.get("新闻标题", "新闻")))
    summary = _clean(str(row.get("新闻内容", title)))
    return ResearchEvent(
        symbol=symbol.upper(),
        type="news",
        source="eastmoney",
        title=title,
        summary=summary[:180] or title,
        published_at=_published_date(row.get("发布时间")),
        sentiment=_sentiment(f"{title} {summary}"),
        impact=_impact(title),
    )


def _published_date(value: object) -> str:
    text = str(value or "")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt).date().isoformat()
        except ValueError:
            continue
    return date.today().isoformat()


def _clean(value: str) -> str:
    return value.replace("<em>", "").replace("</em>", "").replace("\u3000", "").strip()


def _sentiment(text: str) -> float:
    negative = ("下滑", "亏损", "减持", "处罚", "风险", "终止", "诉讼", "承压", "问询")
    positive = ("增长", "突破", "中标", "回购", "增持", "预增", "创新", "合作", "订单")
    if any(word in text for word in negative):
        return -0.25
    if any(word in text for word in positive):
        return 0.25
    return 0.0


def _impact(title: str) -> float:
    important = ("业绩", "订单", "合作", "回购", "增持", "减持", "处罚", "问询", "新高")
    return 0.65 if any(word in title for word in important) else 0.4
