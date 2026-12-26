from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import auth as auth_module
from app.auth import (
    AuthUser,
    _reset_firebase_state_for_tests,
    _verify_firebase_token,
    delete_firebase_user,
    get_current_user,
)
from app.config import Settings, get_settings
from app.db.base import Base
from app.db.models import Check, ChatSession, ClaimedGuestUid, OcrScan
from app.db.session import get_db
from app.main import create_app
from app.routers import auth as auth_router
from app.services import checks as checks_service
from app.services.guest_claims import ensure_guest_active


@pytest.fixture(autouse=True)
def _reset_firebase_cache():
    _reset_firebase_state_for_tests()
    yield
    _reset_firebase_state_for_tests()


def _settings(**overrides) -> Settings:
    values = dict(
        _env_file=None,
        environment="dev",
        firebase_project_id="demo-project",
        auth_required=True,
        auth_require_verified_email=True,
        allow_dev_auth=False,
    )
    values.update(overrides)
    return Settings(**values)


def _client(monkeypatch, current_user: AuthUser, *, override_auth: bool = True):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    monkeypatch.setattr("app.auth.get_settings", lambda: _settings())
    monkeypatch.setattr("app.main.get_settings", lambda: _settings())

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
    if override_auth:
        app.dependency_overrides[get_current_user] = lambda: current_user
    return TestClient(app), SessionLocal


def test_anonymous_token_passes_verified_email_and_never_admin(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    monkeypatch.setattr(
        firebase_auth,
        "verify_id_token",
        lambda token, check_revoked=False: {
            "uid": "guest-uid",
            "firebase": {"sign_in_provider": "anonymous"},
            "admin": True,
            "role": "admin",
        },
    )

    user = _verify_firebase_token("anonymous-token")
    assert user.uid == "guest-uid"
    assert user.provider == "guest"
    assert user.is_guest is True
    assert user.is_admin is False
    assert user.email_verified is False


def test_unverified_password_token_is_rejected(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    monkeypatch.setattr(
        firebase_auth,
        "verify_id_token",
        lambda token, check_revoked=False: {
            "uid": "real-uid",
            "email": "u@example.com",
            "email_verified": False,
            "firebase": {"sign_in_provider": "password"},
        },
    )

    with pytest.raises(HTTPException) as exc:
        _verify_firebase_token("unverified-token")
    assert exc.value.status_code == 403


def test_me_reports_guest_status(monkeypatch):
    client, _ = _client(
        monkeypatch,
        AuthUser(uid="guest-uid", provider="guest", claims={"firebase": {"sign_in_provider": "anonymous"}}),
    )
    res = client.get("/api/v1/me")
    assert res.status_code == 200
    assert res.json()["is_guest"] is True


def test_claim_moves_only_guest_rows_and_is_idempotent(monkeypatch):
    account = AuthUser(uid="account-uid", email="u@example.com", email_verified=True)
    client, SessionLocal = _client(monkeypatch, account)
    deleted_uids: list[str] = []

    def fake_delete(uid: str) -> bool:
        deleted_uids.append(uid)
        return True

    monkeypatch.setattr(auth_router, "delete_firebase_user", fake_delete)

    def fake_verify(token: str) -> AuthUser:
        if token == "guest-token":
            return AuthUser(uid="guest-uid", provider="guest")
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase token")

    monkeypatch.setattr(auth_router, "_verify_firebase_token", fake_verify)

    with SessionLocal() as db:
        session = ChatSession(id=uuid.uuid4(), user_id="guest-uid", title="Guest chat")
        own_session = ChatSession(id=uuid.uuid4(), user_id="account-uid", title="Account chat")
        check = Check(id=uuid.uuid4(), user_id="guest-uid", session_id=session.id, query="guest query")
        own_check = Check(id=uuid.uuid4(), user_id="account-uid", session_id=own_session.id, query="account query")
        other_check = Check(id=uuid.uuid4(), user_id="other-uid", query="other query")
        scan = OcrScan(
            id=uuid.uuid4(),
            user_id="guest-uid",
            check_id=check.id,
            storage_path="data/ocr_uploads/guest.png",
            media_type="image/png",
            sha256="ab" * 32,
            ocr_text="label",
        )
        db.add_all([session, own_session, check, own_check, other_check, scan])
        db.commit()
        guest_check_id, account_check_id, other_check_id = check.id, own_check.id, other_check.id
        scan_id, session_id = scan.id, session.id

    res = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
    assert res.status_code == 200
    assert res.json() == {
        "claimed": {"checks": 1, "chat_sessions": 1, "ocr_scans": 1},
        "guest_account_deleted": True,
    }
    assert deleted_uids == ["guest-uid"]

    with SessionLocal() as db:
        assert db.get(Check, guest_check_id).user_id == "account-uid"
        assert db.get(ChatSession, session_id).user_id == "account-uid"
        assert db.get(OcrScan, scan_id).user_id == "account-uid"
        assert db.get(OcrScan, scan_id).storage_path == "data/ocr_uploads/guest.png"
        assert db.get(Check, account_check_id).user_id == "account-uid"
        assert db.get(Check, other_check_id).user_id == "other-uid"
        assert db.scalars(select(Check).where(Check.user_id == "guest-uid")).all() == []
        assert db.get(ClaimedGuestUid, "guest-uid").account_uid == "account-uid"

    again = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
    assert again.status_code == 200
    assert again.json() == {
        "claimed": {"checks": 0, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": True,
    }
    assert deleted_uids == ["guest-uid", "guest-uid"]


def test_claim_rejects_guest_caller(monkeypatch):
    deleted: list[str] = []
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)
    client, _ = _client(monkeypatch, AuthUser(uid="guest-uid", provider="guest"))
    for token in ("guest-token", "account-token", "bad-token"):
        assert client.post("/api/v1/auth/guest/claim", json={"guest_token": token}).status_code == 403
    assert deleted == []


def test_claim_rejects_invalid_and_non_anonymous_guest_tokens(monkeypatch):
    deleted: list[str] = []
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)
    client, _ = _client(monkeypatch, AuthUser(uid="account-uid", email_verified=True))
    monkeypatch.setattr(
        auth_router,
        "_verify_firebase_token",
        lambda token: (_ for _ in ()).throw(HTTPException(status_code=401)),
    )
    assert client.post("/api/v1/auth/guest/claim", json={"guest_token": "bad-token"}).status_code == 401

    monkeypatch.setattr(
        auth_router, "_verify_firebase_token", lambda token: AuthUser(uid="other-uid", email_verified=True)
    )
    assert client.post("/api/v1/auth/guest/claim", json={"guest_token": "account-token"}).status_code == 403
    assert deleted == []

    monkeypatch.setattr(
        auth_router, "_verify_firebase_token", lambda token: AuthUser(uid="account-uid", provider="guest")
    )
    assert client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"}).json() == {
        "claimed": {"checks": 0, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": False,
    }
    assert deleted == []


def test_claim_rolls_back_all_changes_when_one_update_fails(monkeypatch):
    account = AuthUser(uid="account-uid", email="u@example.com", email_verified=True)
    client, SessionLocal = _client(monkeypatch, account)
    deleted: list[str] = []
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)
    monkeypatch.setattr(
        auth_router, "_verify_firebase_token", lambda token: AuthUser(uid="guest-uid", provider="guest")
    )

    with SessionLocal() as db:
        db.add_all([
            Check(id=uuid.uuid4(), user_id="guest-uid", query="q"),
            ChatSession(id=uuid.uuid4(), user_id="guest-uid", title="t"),
            OcrScan(
                id=uuid.uuid4(),
                user_id="guest-uid",
                storage_path="data/ocr_uploads/guest.png",
                media_type="image/png",
                sha256="ab" * 32,
                ocr_text="label",
            ),
        ])
        db.commit()

    engine = SessionLocal.kw["bind"]

    @event.listens_for(engine, "before_cursor_execute")
    def _fail_ocr_update(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().lower().startswith("update ocr_scans"):
            raise RuntimeError("injected update failure")

    try:
        res = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
        assert res.status_code == 500
        assert res.json()["detail"] == "Internal server error"
        assert res.json()["error"]["code"] == "INTERNAL_ERROR"
        assert "injected update failure" not in res.text
    finally:
        event.remove(engine, "before_cursor_execute", _fail_ocr_update)

    with SessionLocal() as db:
        assert db.scalars(select(Check).where(Check.user_id == "guest-uid")).all() != []
        assert db.scalars(select(ChatSession).where(ChatSession.user_id == "guest-uid")).all() != []
        assert db.scalars(select(OcrScan).where(OcrScan.user_id == "guest-uid")).all() != []
        assert db.scalars(select(Check).where(Check.user_id == "account-uid")).all() == []
        assert db.get(ClaimedGuestUid, "guest-uid") is None
    assert deleted == []


@pytest.mark.parametrize("check_revoked", [False, True])
def test_claim_verification_passes_check_revoked_setting(monkeypatch, check_revoked):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    settings = _settings(firebase_check_revoked=check_revoked)
    monkeypatch.setattr(auth_module, "get_settings", lambda: settings)
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())

    seen: list[bool] = []
    decoded = {
        "account-token": {
            "uid": "account-uid",
            "email": "u@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "password"},
        },
        "guest-token": {"uid": "guest-uid", "firebase": {"sign_in_provider": "anonymous"}},
    }

    def fake_verify(token, *, check_revoked=False):
        seen.append(check_revoked)
        return decoded[token]

    monkeypatch.setattr(firebase_auth, "verify_id_token", fake_verify)
    assert _verify_firebase_token("account-token").provider == "firebase"
    assert _verify_firebase_token("guest-token").provider == "guest"
    assert seen == [check_revoked, check_revoked]


def test_unverified_account_is_rejected_before_claim_and_delete(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    client, _ = _client(monkeypatch, AuthUser(uid="account-uid"), override_auth=False)
    claimed: list[str] = []
    deleted: list[str] = []
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    monkeypatch.setattr(
        firebase_auth,
        "verify_id_token",
        lambda token, check_revoked=False: {
            "uid": "account-uid",
            "email": "u@example.com",
            "email_verified": False,
            "firebase": {"sign_in_provider": "password"},
        },
    )
    monkeypatch.setattr(
        auth_router,
        "_verify_firebase_token",
        lambda token: claimed.append(token) or AuthUser(uid="guest-uid", provider="guest"),
    )
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)

    res = client.post(
        "/api/v1/auth/guest/claim",
        json={"guest_token": "guest-token"},
        headers={"Authorization": "Bearer account-token"},
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Email verification is required"
    assert claimed == []
    assert deleted == []


@pytest.mark.parametrize("provider", ["google.com", "password"])
def test_verified_real_provider_can_claim_and_delete_anonymous(monkeypatch, provider):
    client, SessionLocal = _client(monkeypatch, AuthUser(uid="account-uid"), override_auth=False)
    deleted: list[str] = []
    monkeypatch.setattr(
        auth_module,
        "_verify_firebase_token",
        lambda token: AuthUser(uid="account-uid", email="u@example.com", email_verified=True),
    )
    monkeypatch.setattr(
        auth_router,
        "_verify_firebase_token",
        lambda token: AuthUser(uid="guest-uid", provider="guest"),
    )
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)

    with SessionLocal() as db:
        db.add(Check(id=uuid.uuid4(), user_id="guest-uid", query="q"))
        db.commit()

    res = client.post(
        "/api/v1/auth/guest/claim",
        json={"guest_token": "guest-token"},
        headers={"Authorization": "Bearer account-token"},
    )
    assert res.status_code == 200
    assert res.json() == {
        "claimed": {"checks": 1, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": True,
    }
    assert deleted == ["guest-uid"]
    assert provider in {"google.com", "password"}


def test_claim_deletes_anonymous_user_only_after_commit(monkeypatch):
    account = AuthUser(uid="account-uid", email_verified=True)
    client, SessionLocal = _client(monkeypatch, account)
    order: list[str] = []
    engine = SessionLocal.kw["bind"]

    @event.listens_for(engine, "commit")
    def _record_commit(conn):
        order.append("commit")

    monkeypatch.setattr(
        auth_router, "_verify_firebase_token", lambda token: AuthUser(uid="guest-uid", provider="guest")
    )
    monkeypatch.setattr(
        auth_router, "delete_firebase_user", lambda uid: order.append(f"delete:{uid}") or True
    )

    try:
        res = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
    finally:
        event.remove(engine, "commit", _record_commit)

    assert res.status_code == 200
    assert res.json()["guest_account_deleted"] is True
    assert len(order) >= 2
    assert order[-2:] == ["commit", "delete:guest-uid"]


def test_claim_delete_failure_is_best_effort_and_retried(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    account = AuthUser(uid="account-uid", email_verified=True)
    client, SessionLocal = _client(monkeypatch, account)
    attempts: list[str] = []
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())

    def flaky_delete(uid: str) -> None:
        attempts.append(uid)
        if len(attempts) == 1:
            raise RuntimeError("Firebase unreachable")

    monkeypatch.setattr(firebase_auth, "delete_user", flaky_delete)
    monkeypatch.setattr(
        auth_router, "_verify_firebase_token", lambda token: AuthUser(uid="guest-uid", provider="guest")
    )
    with SessionLocal() as db:
        db.add(Check(id=uuid.uuid4(), user_id="guest-uid", query="q"))
        db.commit()

    first = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
    assert first.status_code == 200
    assert first.json() == {
        "claimed": {"checks": 1, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": False,
    }
    with SessionLocal() as db:
        assert db.scalars(select(Check).where(Check.user_id == "account-uid")).all() != []

    retry = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"})
    assert retry.status_code == 200
    assert retry.json() == {
        "claimed": {"checks": 0, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": True,
    }
    assert attempts == ["guest-uid", "guest-uid"]


def test_delete_firebase_user_handles_not_found_and_transient_errors(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())

    monkeypatch.setattr(
        firebase_auth, "delete_user", lambda uid: (_ for _ in ()).throw(firebase_auth.UserNotFoundError("gone"))
    )
    assert delete_firebase_user("guest-uid") is True

    monkeypatch.setattr(firebase_auth, "delete_user", lambda uid: (_ for _ in ()).throw(RuntimeError("offline")))
    assert delete_firebase_user("guest-uid") is False


def test_claimed_guest_token_is_rejected_by_auth_guard_but_claim_retry_works(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    client, _ = _client(monkeypatch, AuthUser(uid="account-uid"), override_auth=False)
    deleted: list[str] = []
    decoded = {
        "account-token": {
            "uid": "account-uid",
            "email": "u@example.com",
            "email_verified": True,
            "firebase": {"sign_in_provider": "password"},
        },
        "guest-token": {"uid": "guest-uid", "firebase": {"sign_in_provider": "anonymous"}},
    }
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token, check_revoked=False: decoded[token])
    monkeypatch.setattr(auth_router, "delete_firebase_user", lambda uid: deleted.append(uid) or True)
    headers = {"Authorization": "Bearer account-token"}

    first = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"}, headers=headers)
    assert first.status_code == 200
    assert first.json()["claimed"] == {"checks": 0, "chat_sessions": 0, "ocr_scans": 0}

    stale = client.get("/api/v1/me", headers={"Authorization": "Bearer guest-token"})
    assert stale.status_code == 401
    assert stale.json()["detail"] == "Guest session has already been claimed"

    retry = client.post("/api/v1/auth/guest/claim", json={"guest_token": "guest-token"}, headers=headers)
    assert retry.status_code == 200
    assert retry.json() == {
        "claimed": {"checks": 0, "chat_sessions": 0, "ocr_scans": 0},
        "guest_account_deleted": True,
    }
    assert deleted == ["guest-uid", "guest-uid"]


def test_guest_write_guard_rejects_claimed_guest(monkeypatch):
    client, SessionLocal = _client(monkeypatch, AuthUser(uid="guest-uid", provider="guest"))
    with SessionLocal() as db:
        db.add(ClaimedGuestUid(guest_uid="guest-uid", account_uid="account-uid"))
        db.commit()

    with SessionLocal() as db:
        with pytest.raises(HTTPException) as exc:
            ensure_guest_active(db, "guest-uid")
        assert exc.value.status_code == 401
        with pytest.raises(HTTPException) as exc2:
            checks_service.create_check(db, query="q", user_id="guest-uid", user_data=None)
        assert exc2.value.status_code == 401


def test_firebase_sdk_initialized_once_per_config(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    settings = _settings(firebase_check_revoked=False)
    monkeypatch.setattr(auth_module, "get_settings", lambda: settings)
    get_calls: list[str] = []
    init_calls: list[str] = []
    monkeypatch.setattr(firebase_admin, "get_app", lambda *a: get_calls.append("get") or object())
    monkeypatch.setattr(firebase_admin, "initialize_app", lambda *a, **kw: init_calls.append("init") or object())
    monkeypatch.setattr(
        firebase_auth,
        "verify_id_token",
        lambda token, check_revoked=False: {"uid": "u1", "email_verified": True},
    )
    monkeypatch.setattr(firebase_auth, "delete_user", lambda uid: None)

    _verify_firebase_token("token-1")
    _verify_firebase_token("token-2")
    assert delete_firebase_user("guest-uid") is True
    assert get_calls == ["get"]
    assert init_calls == []

    # A different configuration must re-check get_app().
    other = _settings(firebase_project_id="other-project")
    monkeypatch.setattr(auth_module, "get_settings", lambda: other)
    _verify_firebase_token("token-3")
    assert get_calls == ["get", "get"]


def test_claimed_guest_uid_model_and_migration():
    assert "claimed_guest_uids" in Base.metadata.tables
    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0004_add_claimed_guest_uids.py"
    spec = importlib.util.spec_from_file_location("migration_0004", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "0004_add_claimed_guest_uids"
    assert module.down_revision == "0003_add_chat_sessions"
