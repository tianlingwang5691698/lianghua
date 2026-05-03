from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base
from app.services.research_event_store import list_research_events, merge_research_events
from packages.research.event_store import ResearchEvent


def test_research_event_store_merges_without_duplicates() -> None:
    session = make_session()
    event = ResearchEvent(
        symbol="300750.SZ",
        type="news",
        source="eastmoney",
        title="测试新闻",
        summary="测试摘要",
        published_at="2026-05-03",
        sentiment=0.2,
        impact=0.6,
    )

    first = merge_research_events(session, [event])
    second = merge_research_events(session, [event])
    rows = list_research_events(session, "300750.SZ")

    assert first["added"] == 1
    assert second["added"] == 0
    assert len(rows) == 1
    assert rows[0].title == "测试新闻"

    session.close()


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return Session(engine)
