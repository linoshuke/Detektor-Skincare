from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import AuthUser, get_current_user
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app


def _app():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: SessionLocal()
    return app


def test_me_endpoint(monkeypatch):
    app = _app()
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
    assert data["is_guest"] is False
    assert data["claims"]["admin"] is True


def test_me_filters_non_whitelisted_claims():
    app = _app()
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
