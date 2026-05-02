from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ResearchInput:
    symbol: str
    name: str
    sector_code: str
    sector_name: str
    is_leader: bool
    strategy: str
    closed_trades: int
    win_rate: float
    average_return: float
    profit_factor: float
    max_drawdown: float
    candidate: bool = False
    news_sentiment: float | None = None
    notice_sentiment: float | None = None
    news_count: int = 0
    notice_count: int = 0
    research_source: str = "placeholder"
    value_score: float | None = None


def score_stock_research(item: ResearchInput) -> dict[str, Any]:
    tech_score = _bounded(
        45
        + item.average_return * 500
        + item.win_rate * 30
        + min(item.closed_trades, 30) * 0.6
        + min(item.profit_factor, 3) * 6
        - item.max_drawdown * 120
        + (12 if item.candidate else 0)
    )
    sector_score = _bounded(62 + (10 if item.sector_code else 0) + (8 if item.is_leader else 0))
    news_score = _sentiment_to_score(item.news_sentiment)
    notice_score = _sentiment_to_score(item.notice_sentiment)
    value_score = _bounded(item.value_score if item.value_score is not None else 50)
    risk_score = _bounded(100 - item.max_drawdown * 180 - (20 if item.closed_trades == 0 else 0))

    final_score = _bounded(
        tech_score * 0.40
        + sector_score * 0.15
        + news_score * 0.10
        + notice_score * 0.15
        + value_score * 0.15
        - (100 - risk_score) * 0.05
    )
    return {
        "symbol": item.symbol,
        "name": item.name,
        "sector_code": item.sector_code,
        "sector_name": item.sector_name,
        "strategy": item.strategy,
        "research_only": True,
        "final_score": round(final_score, 1),
        "rating": _rating(final_score),
        "components": {
            "tech": round(tech_score, 1),
            "sector": round(sector_score, 1),
            "news": round(news_score, 1),
            "notice": round(notice_score, 1),
            "value": round(value_score, 1),
            "risk": round(risk_score, 1),
        },
        "weights": {
            "tech": 0.40,
            "sector": 0.15,
            "news": 0.10,
            "notice": 0.15,
            "value": 0.15,
            "risk_penalty": -0.05,
        },
        "explain": _explain(item, tech_score, sector_score, risk_score),
        "data_status": {
            "news": item.research_source if item.news_count > 0 else "empty",
            "notice": item.research_source if item.notice_count > 0 else "empty",
            "value": "placeholder",
            "tech": "live_from_cached_bars",
        },
    }


def _sentiment_to_score(value: float | None) -> float:
    if value is None:
        return 50
    return _bounded(50 + value * 50)


def _bounded(value: float) -> float:
    return min(100, max(0, value))


def _rating(score: float) -> str:
    if score >= 75:
        return "强关注"
    if score >= 60:
        return "观察"
    if score >= 45:
        return "中性"
    return "回避"


def _explain(item: ResearchInput, tech_score: float, sector_score: float, risk_score: float) -> list[str]:
    rows = [
        f"技术分 {tech_score:.1f}: 闭合{item.closed_trades}笔，胜率{item.win_rate * 100:.1f}%，均收{item.average_return * 100:.1f}%",
        f"板块分 {sector_score:.1f}: {item.sector_name or '未归属板块'}{' 核心股' if item.is_leader else ''}",
        f"风险分 {risk_score:.1f}: 最大回撤{item.max_drawdown * 100:.1f}%",
    ]
    rows.append(f"新闻{item.news_count}条/公告{item.notice_count}条，来源 {item.research_source}")
    return rows
