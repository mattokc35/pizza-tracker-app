"""Pytest fixtures: an isolated SQLite in-memory DB wired through the app's
dependency-injection, plus a FastAPI TestClient with auth stubbed to a mock
user (matching AUTH_STUB_MODE).
"""
import os

os.environ.setdefault("AUTH_STUB_MODE", "true")
# Photo processing (Phase 4) runs via Celery; force eager/in-process
# execution so tests don't need a real Redis broker/worker.
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app


@pytest.fixture(autouse=True)
def _isolated_stub_storage(tmp_path, monkeypatch):
    """Point the stub storage client at a per-test tmp dir so photo tests
    don't read/write files under the repo's real .stub_storage/ directory."""
    monkeypatch.setattr(settings, "stub_storage_dir", str(tmp_path / "stub_storage"))


@pytest.fixture()
def db_session(monkeypatch):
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

    # Normally seeded by Alembic migration 0009 (not run against this
    # Base.metadata.create_all-built test DB): seed the "Deleted User"
    # placeholder account deletion (see app.crud.anonymize_and_delete_user)
    # reassigns content to.
    from app.crud import ensure_deleted_user_placeholder

    seed_session = TestingSessionLocal()
    ensure_deleted_user_placeholder(seed_session)
    seed_session.commit()
    seed_session.close()

    # Photo processing runs the `process_photo` Celery task in eager mode
    # (see CELERY_TASK_ALWAYS_EAGER above), which opens its own DB session
    # via `app.database.SessionLocal` rather than the `get_db` dependency.
    # Point it at this same in-memory engine so the task sees rows the test
    # just created (instead of trying to reach the real Postgres DB).
    import app.database as database_module

    monkeypatch.setattr(database_module, "SessionLocal", TestingSessionLocal)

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
