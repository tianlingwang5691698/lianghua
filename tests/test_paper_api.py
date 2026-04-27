from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Base, FillRecord, OrderRecord, PositionRecord
from apps.api.app.main import app


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = Session(engine)
    session.add(PositionRecord(symbol="000001.SZ", quantity=100, available_quantity=100, avg_cost=Decimal("10")))
    session.add(OrderRecord(symbol="000001.SZ", side="buy", quantity=100, price=Decimal("10"), status="filled"))
    session.flush()
    session.add(FillRecord(order_id=1, symbol="000001.SZ", side="buy", quantity=100, price=Decimal("10")))
    session.commit()
    return session


def test_paper_query_endpoints() -> None:
    session = make_session()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    assert client.get("/paper/positions").json()[0]["symbol"] == "000001.SZ"
    assert client.get("/paper/orders").json()[0]["status"] == "filled"
    assert client.get("/paper/fills").json()[0]["quantity"] == 100
    assert client.get("/paper/account").json()["cash"] == 0.0

    app.dependency_overrides.clear()
    session.close()
