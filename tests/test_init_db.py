from sqlalchemy import create_engine

from app.models import Base


def test_metadata_can_create_all_tables() -> None:
    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(bind=engine)

    assert len(Base.metadata.tables) >= 4
