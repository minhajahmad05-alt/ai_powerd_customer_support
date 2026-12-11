import itertools
from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers all tables)
from app.api.deps import get_db
from app.core.database import Base
from app.main import app as fastapi_app
from app.models import Customer, Invoice, Order, Ticket
from app.tools import crm_tools


@pytest.fixture(autouse=True)
def no_real_services(request, monkeypatch):
    """Fail loudly if a unit test reaches a real external service (OpenAI, Qdrant, Mem0).
    Tests marked 'live' are exempt."""
    if request.node.get_closest_marker("live"):
        return

    def blocked(*args, **kwargs):
        raise AssertionError("A unit test tried to use a real external service; mock it")

    monkeypatch.setattr("app.services.memory_service.get_memory", blocked)
    monkeypatch.setattr("app.services.kb_service.get_kb_vector_store", blocked)
    monkeypatch.setattr("app.tools.runner.ChatOpenAI", blocked)
    monkeypatch.setattr("app.services.copilot_draft.ChatOpenAI", blocked)


@pytest.fixture()
def session_factory(monkeypatch):
    """A fresh in-memory database per test. The CRM tools open their own sessions
    through crm_tools.SessionLocal, so that is pointed at the test database too."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared connection, so every session sees the same data
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    monkeypatch.setattr(crm_tools, "SessionLocal", factory)
    yield factory
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    # No "with": the lifespan (create_all on the real database) must not run
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()


# ---------------------------------------------------------------- data factories
def _save(db, obj):
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@pytest.fixture()
def make_customer(db):
    counter = itertools.count(1)

    def _make(**overrides):
        n = next(counter)
        values = {"name": f"Customer {n}", "email": f"customer{n}@example.com", "plan": "pro"}
        return _save(db, Customer(**{**values, **overrides}))

    return _make


@pytest.fixture()
def make_ticket(db):
    def _make(customer, **overrides):
        values = {
            "customer_id": customer.id,
            "subject": "Subject",
            "body": "Body",
            "status": "open",
            "priority": "medium",
            "category": "general",
            "created_at": datetime(2026, 12, 1, 12, 0),
        }
        return _save(db, Ticket(**{**values, **overrides}))

    return _make


@pytest.fixture()
def make_order(db):
    def _make(customer, **overrides):
        values = {
            "customer_id": customer.id,
            "product": "Pro Plan",
            "amount": Decimal("29.00"),
            "status": "active",
            "ordered_at": datetime(2026, 11, 29, 12, 0),
        }
        return _save(db, Order(**{**values, **overrides}))

    return _make


@pytest.fixture()
def make_invoice(db):
    def _make(customer, order=None, **overrides):
        values = {
            "customer_id": customer.id,
            "order_id": order.id if order else None,
            "amount": Decimal("29.00"),
            "status": "paid",
            "issued_at": datetime(2026, 11, 29, 12, 0),
        }
        return _save(db, Invoice(**{**values, **overrides}))

    return _make
