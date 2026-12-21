from __future__ import annotations

from fastapi.testclient import TestClient

from app.auth import AuthUser, get_current_user
from app.db.session import get_db
from app.main import create_app


def _override_auth(app):
    app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="u1", is_admin=False, claims={})


class BadDb:
    def execute(self, statement):
        raise RuntimeError("secret-dsn")


def test_docs_disabled_outside_dev(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "demo")
    from app.config import get_settings
    get_settings.cache_clear()
    try:
        app = create_app()
        client = TestClient(app)
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    finally:
        get_settings.cache_clear()


def test_barcode_path_is_validated(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "dev")
    from app.config import get_settings
    get_settings.cache_clear()
    try:
        app = create_app()
        _override_auth(app)
        app.dependency_overrides[get_db] = lambda: BadDb()
        client = TestClient(app)
        resp = client.post("/api/v1/checks/00000000-0000-0000-0000-000000000000/select-candidate", json={"selected_barcode": "../bad"})
        assert resp.status_code == 422
    finally:
        get_settings.cache_clear()
