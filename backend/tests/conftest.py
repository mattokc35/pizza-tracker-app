"""Pytest fixtures: an isolated SQLite in-memory DB wired through the app's
dependency-injection, plus a FastAPI TestClient with auth stubbed to a mock
user (matching AUTH_STUB_MODE).
"""
import os

os.environ.setdefault("AUTH_STUB_MODE", "true")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def db_session():
    # StaticPool keeps a single shared connection alive so the same
    # in-memory SQLite database is visible across the test client's
    # worker-thread requests and the fixture's own session.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def claims_as():
    """Returns a function that overrides the current request's JWT claims
    (sub/email/username/role claim), so tests can act as distinct users
    (e.g. a regular user flagging a rating vs. an admin resolving it)
    without needing a real Auth0 tenant."""
    from app.auth import get_current_claims

    def _set(sub: str, email: str, username: str, role: str | None = None):
        claims = {"sub": sub, "email": email, "username": username}
        if role is not None:
            claims["https://pizza-tracker/roles"] = [role]
        app.dependency_overrides[get_current_claims] = lambda: claims

    yield _set
    from app.auth import get_current_claims as _claims_dep

    app.dependency_overrides.pop(_claims_dep, None)
