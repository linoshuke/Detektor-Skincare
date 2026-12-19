from __future__ import annotations

from fastapi.testclient import TestClient

from app.auth import AuthUser, get_current_user
from app.main import create_app


def test_me_endpoint(monkeypatch):
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid="u-me", email="u@example.com", email_verified=True, is_admin=True, claims={"admin": True, "role": "admin"}
    )
    client = TestClient(app)
    res = client.get("/api/v1/me")
    assert res.status_code == 200
    data = res.json()
    assert data["uid"] == "u-me"
    assert data["email"] == "u@example.com"
    assert data["email_verified"] is True
    assert data["is_admin"] is True
    assert data["claims"]["admin"] is True
