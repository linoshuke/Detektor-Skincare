from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.models import LlmCall
from app.db.session import get_db
from app.main import create_app


def _make_client(monkeypatch, *, is_admin: bool):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    app = create_app()

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid="admin" if is_admin else "user",
        email="u@example.com",
        is_admin=is_admin,
        claims={},
    )
    return TestClient(app), testing_session


def test_admin_llm_status_ok(monkeypatch):
    monkeypatch.setattr(
        "app.routers.admin.status_report",
        lambda: {"config": {"model": "test"}, "available": True, "usage": {"day_requests": 1}},
    )
    client, _ = _make_client(monkeypatch, is_admin=True)

    res = client.get("/api/v1/admin/llm/status")
    assert res.status_code == 200
    assert res.json()["config"]["model"] == "test"


def test_admin_llm_status_forbidden_for_non_admin(monkeypatch):
    client, _ = _make_client(monkeypatch, is_admin=False)

    res = client.get("/api/v1/admin/llm/status")
    assert res.status_code == 403
    assert res.json()["detail"] == "Admin privileges required"


def test_admin_llm_ping_and_models(monkeypatch):
    monkeypatch.setattr(
        "app.routers.admin.run_ping",
        lambda: {"result": {"status": "ok", "ok": True}, "usage": {"day_requests": 1}},
    )
    monkeypatch.setattr(
        "app.routers.admin.run_list_models",
        lambda: {"result": {"status": "ok", "ok": True}, "usage": {"day_requests": 2}},
    )
    client, _ = _make_client(monkeypatch, is_admin=True)

    ping = client.post("/api/v1/admin/llm/ping", json={})
    assert ping.status_code == 200
    assert ping.json()["result"]["status"] == "ok"

    models = client.post("/api/v1/admin/llm/models", json={})
    assert models.status_code == 200
    assert models.json()["usage"]["day_requests"] == 2


def test_admin_llm_calls_from_db(monkeypatch):
    client, testing_session = _make_client(monkeypatch, is_admin=True)
    with testing_session() as db:
        db.add(
            LlmCall(
                ts=123.0,
                day="2026-12-18",
                model="gemini-test",
                kind="ping",
                prompt_tokens=3,
                output_tokens=4,
                total_tokens=7,
                status="ok",
                latency_ms=50,
            )
        )
        db.commit()

    res = client.get("/api/v1/admin/llm/calls?limit=5")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["model"] == "gemini-test"
    assert items[0]["total_tokens"] == 7


def test_admin_users_lists_register_login_methods(monkeypatch):
    page = SimpleNamespace(
        users=[
            SimpleNamespace(
                uid="u1",
                email="a@example.com",
                provider_data=[SimpleNamespace(provider_id="password")],
                user_metadata=SimpleNamespace(
                    creation_timestamp=1700000000000, last_sign_in_timestamp=1700001000000
                ),
            ),
            SimpleNamespace(
                uid="u2",
                email=None,
                provider_data=[SimpleNamespace(provider_id="anonymous")],
                user_metadata=SimpleNamespace(creation_timestamp=1700002000000, last_sign_in_timestamp=None),
            ),
        ],
        next_page_token="next",
    )
    monkeypatch.setattr(
        "app.routers.admin._ensure_firebase_app",
        lambda settings: (None, SimpleNamespace(list_users=lambda **kw: page), None),
    )
    client, _ = _make_client(monkeypatch, is_admin=True)

    res = client.get("/api/v1/admin/users?limit=10")
    assert res.status_code == 200
    body = res.json()
    assert body["next_page_token"] == "next"
    assert body["items"][0]["method"] == "Email/Password"
    assert body["items"][1]["method"] == "Anonymous"
    assert body["items"][1]["last_sign_in_at_ms"] is None
    assert "password_hash" not in body["items"][0]


def test_admin_users_forbidden_for_non_admin(monkeypatch):
    client, _ = _make_client(monkeypatch, is_admin=False)

    res = client.get("/api/v1/admin/users")
    assert res.status_code == 403
