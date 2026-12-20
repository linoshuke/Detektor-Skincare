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


def test_me_filters_non_whitelisted_claims():
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid="u-me",
        email="u@example.com",
        email_verified=True,
        claims={
            "admin": True,
            "role": "admin",
            "user_id": "u-me",
            "firebase": {"sign_in_provider": "password"},
            "secret": "should-not-leak",
            "unexpected": 123,
        },
    )
    res = TestClient(app).get("/api/v1/me")
    assert res.status_code == 200
    claims = res.json()["claims"]
    assert claims["admin"] is True
    assert claims["role"] == "admin"
    assert claims["user_id"] == "u-me"
    assert claims["firebase"] == {"sign_in_provider": "password"}
    assert "secret" not in claims
    assert "unexpected" not in claims
