from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ResearchEventRecord
from packages.research.event_store import ResearchEvent, event_key, load_all_research_events


def seed_research_events_from_json(session: Session, path: str) -> int:
    if session.query(ResearchEventRecord.id).limit(1).first() is not None:
        return 0
    return merge_research_events(session, load_all_research_events(path))["added"]


def list_research_events(session: Session, symbol: str, *, limit: int = 100) -> list[ResearchEvent]:
    records = (
        session.query(ResearchEventRecord)
        .filter(ResearchEventRecord.symbol == symbol.upper())
        .order_by(ResearchEventRecord.published_at.desc(), ResearchEventRecord.id.desc())
        .limit(limit)
        .all()
    )
    return [_record_to_event(record) for record in records]


def merge_research_events(session: Session, events: list[ResearchEvent]) -> dict[str, object]:
    before = session.query(ResearchEventRecord).count()
    added = 0
    for event in events:
        if _exists(session, event):
            continue
        session.add(_event_to_record(event))
        try:
            session.flush()
            added += 1
        except IntegrityError:
            session.rollback()
    session.commit()
    after = session.query(ResearchEventRecord).count()
    return {"before": before, "after": after, "added": added, "path": "sqlite:research_events"}


def _exists(session: Session, event: ResearchEvent) -> bool:
    symbol, type_, source, published_at, title = event_key(event)
    return (
        session.query(ResearchEventRecord.id)
        .filter(
            ResearchEventRecord.symbol == symbol,
            ResearchEventRecord.type == type_,
            ResearchEventRecord.source == source,
            ResearchEventRecord.published_at == published_at,
            ResearchEventRecord.title == title,
        )
        .first()
        is not None
    )


def _event_to_record(event: ResearchEvent) -> ResearchEventRecord:
    return ResearchEventRecord(
        symbol=event.symbol,
        type=event.type,
        source=event.source,
        title=event.title,
        summary=event.summary,
        published_at=event.published_at,
        sentiment=event.sentiment,
        impact=event.impact,
    )


def _record_to_event(record: ResearchEventRecord) -> ResearchEvent:
    return ResearchEvent(
        symbol=record.symbol,
        type=record.type,
        source=record.source,
        title=record.title,
        summary=record.summary,
        published_at=record.published_at,
        sentiment=float(record.sentiment),
        impact=float(record.impact),
    )
