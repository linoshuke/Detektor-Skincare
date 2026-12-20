from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.schemas import AgentReport
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app


def _make_client(monkeypatch, *, user: AuthUser | None = None):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    tmp = Path(tempfile.mkdtemp())
    monkeypatch.setenv("AGENT_LOGS_DIR", str(tmp / "logs"))

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    if user is not None:
        app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)
    return client


def test_readyz_ok(monkeypatch):
    client = _make_client(monkeypatch, user=AuthUser(uid="u1"))
    res = client.get("/readyz")
    assert res.status_code == 200
    assert res.json() == {"status": "ready", "db": "ok"}


def test_auth_required_missing_token(monkeypatch):
    # No auth override; auth_required default is true.
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    get_settings.cache_clear()  # type: ignore[attr-defined]
    client = _make_client(monkeypatch, user=None)
    res = client.post("/api/v1/checks", json={"query": "halo"})
    assert res.status_code == 401
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_rate_limit_returns_429(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, intents=["check_halal"], entities={}, verdict={"overall_risk": "unknown"})

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MINUTE", "1")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_HOUR", "10")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_DAY", "10")
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MINUTE", "100")
    get_settings.cache_clear()  # type: ignore[attr-defined]

    client = _make_client(monkeypatch, user=AuthUser(uid="u-rate"))
    ok = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert ok.status_code == 200
    limited = client.post("/api/v1/checks", json={"query": "cek wardah lagi"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_run_global_limit_blocks_second_user(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={},
                verdict={"overall_risk": "unknown"},
            )

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    monkeypatch.setenv("RATE_LIMIT_RUN_GLOBAL_PER_MINUTE", "1")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MINUTE", "10")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_HOUR", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_DAY", "100")
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MINUTE", "100")
    get_settings.cache_clear()  # type: ignore[attr-defined]

    client = _make_client(monkeypatch, user=AuthUser(uid="u-a"))
    first = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert first.status_code == 200
    assert first.json()["status"] == "completed"

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="u-b")
    second = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert second.status_code == 429
    assert "Retry-After" in second.headers
    get_settings.cache_clear()  # type: ignore[attr-defined]
