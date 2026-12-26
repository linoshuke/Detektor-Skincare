from __future__ import annotations

import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from agent.cache import hash_cache_key, make_cache_key
from app.auth import (
    _export_firebase_emulator_host,
    _is_admin_claims,
    _reset_firebase_state_for_tests,
    _verify_firebase_token,
)
from app.config import Settings, get_settings
from app.db.base import Base
from app.db.models import Check, CheckEvent, ExternalCache, RateLimitBucket
from app.db.session import get_db
from app.main import create_app
from app.routers.checks import CheckCreateRequest
from app.services.cache_store import PostgresCacheStore
from app.services import checks as checks_service
from app.services.checks import get_check
from app.services.rate_limit import enforce_api_limits
from app.auth import AuthUser, get_current_user
from app.routers.checks import SelectCandidateRequest
from agent.assessments import get_bpom
from agent.schemas import AgentReport, Product
from scripts.migrate_legacy_data import import_http_cache, import_runs


@pytest.fixture(autouse=True)
def _reset_firebase_cache():
    _reset_firebase_state_for_tests()
    yield
    _reset_firebase_state_for_tests()


def _memory_engine():
    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )


def test_legacy_null_owner_is_admin_only():
    engine = _memory_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        check = Check(user_id=None, status="completed", query="legacy", intents=[], entities={})
        db.add(check)
        db.commit()
        db.refresh(check)

        with pytest.raises(HTTPException) as denied:
            get_check(db, check.id, user_id="someone", is_admin=False)
        assert denied.value.status_code == 404

        assert get_check(db, check.id, user_id="someone", is_admin=True).id == check.id


def test_close_shared_services_closes_http_clients(monkeypatch):
    class Client:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    obf, halal = Client(), Client()
    monkeypatch.setattr(
        checks_service,
        "_SHARED",
        {"obf_http": obf, "halal_http": halal},
    )

    checks_service.close_shared_services()

    assert obf.closed is True
    assert halal.closed is True
    assert checks_service._SHARED is None


def test_dev_auth_is_opt_in_and_uses_full_token_hash(monkeypatch):
    for name in (
        "FIREBASE_PROJECT_ID",
        "FIREBASE_SERVICE_ACCOUNT_JSON",
        "GOOGLE_APPLICATION_CREDENTIALS",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setenv("ALLOW_DEV_AUTH", "false")
    get_settings.cache_clear()
    with pytest.raises(HTTPException) as err:
        _verify_firebase_token("any-token")
    assert err.value.status_code == 500

    monkeypatch.setenv("ALLOW_DEV_AUTH", "true")
    get_settings.cache_clear()
    first = _verify_firebase_token("token-a")
    second = _verify_firebase_token("token-b")
    assert first.uid.startswith("local:")
    assert first.uid != second.uid
    get_settings.cache_clear()


def test_cache_key_is_fixed_length():
    long_url = "https://example.test/search?" + ("q=panjang&" * 200)
    assert len(make_cache_key(long_url, {"fields": "a,b,c"})) == 64
    assert make_cache_key(long_url, {}) == hash_cache_key(long_url + "|{}")


def test_cache_set_is_atomic_under_concurrency(tmp_path: Path):
    db_path = tmp_path / "cache.db"
    engine = create_engine(
        f"sqlite+pysqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(engine)
    store = PostgresCacheStore(engine)

    def _set(value: int) -> None:
        store.set("shared-key", {"value": value})

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_set, range(4)))

    with Session(engine) as db:
        assert len(db.scalars(select(ExternalCache)).all()) == 1


def test_migrate_runs_and_cache_use_orm_and_dedup(tmp_path: Path):
    engine = _memory_engine()
    Base.metadata.create_all(engine)

    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    report = {"query": "cek wardah", "verdict": {"overall_risk": "low"}, "created_at": "2026-01-01T00:00:00Z"}
    (runs_dir / "run.json").write_text(json.dumps(report), encoding="utf-8")

    first = import_runs(engine, runs_dir, "owner-1", dry_run=False)
    assert first == {"scanned": 1, "inserted": 1, "skipped": 0}
    second = import_runs(engine, runs_dir, "owner-1", dry_run=False)
    assert second == {"scanned": 1, "inserted": 0, "skipped": 1}

    with Session(engine) as db:
        check = db.scalar(select(Check))
        assert check is not None
        assert check.id is not None
        assert check.user_id == "owner-1"
        assert check.report["verdict"] == report["verdict"]
        event = db.scalar(select(CheckEvent))
        assert event is not None
        assert event.seq == 1

    legacy_db = tmp_path / "legacy_cache.db"
    con = sqlite3.connect(legacy_db)
    con.execute("CREATE TABLE cache (key TEXT PRIMARY KEY, ts REAL, value TEXT)")
    con.execute("INSERT INTO cache VALUES (?,?,?)", ("https://x.test|{}", 1.0, '{"ok": true}'))
    con.commit()
    con.close()

    cache_stats = import_http_cache(engine, legacy_db, dry_run=False)
    assert cache_stats["inserted"] == 1
    with Session(engine) as db:
        row = db.get(ExternalCache, hash_cache_key("https://x.test|{}"))
        assert row is not None
        assert row.value == {"ok": True}


def test_request_validation_blocks_blank_and_oversized_input():
    with pytest.raises(ValidationError):
        CheckCreateRequest(query="   ")
    with pytest.raises(ValidationError):
        CheckCreateRequest(query="ok", user_data={"blob": "x" * 20_000})


def test_rate_limit_rejection_rolls_back_earlier_rules(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MINUTE", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MINUTE", "1")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_HOUR", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_DAY", "100")
    get_settings.cache_clear()

    engine = _memory_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        enforce_api_limits(db, subject="user:u", scope="run")
        with pytest.raises(HTTPException) as err:
            enforce_api_limits(db, subject="user:u", scope="run")
        assert err.value.status_code == 429

        counts = {row.scope: int(row.count) for row in db.scalars(select(RateLimitBucket)).all()}
        assert counts["general_per_minute"] == 1
        assert counts["run_per_minute"] == 1
    get_settings.cache_clear()


def test_readyz_does_not_leak_db_error(monkeypatch):
    class BadDb:
        def execute(self, statement):
            raise RuntimeError("secret-dsn")

    app = create_app()
    app.dependency_overrides[get_db] = lambda: BadDb()
    client = TestClient(app)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert "secret-dsn" not in response.text


def test_settings_default_to_production_and_fail_closed():
    assert Settings.model_fields["environment"].default == "production"
    settings = Settings(_env_file=None, environment="production")
    with pytest.raises(RuntimeError, match="Firebase configuration"):
        settings.validate_security()


def test_production_rejects_firebase_auth_emulator():
    settings = Settings(
        _env_file=None,
        environment="production",
        firebase_project_id="real-skincare",
        firebase_auth_emulator_host="127.0.0.1:9099",
    )
    with pytest.raises(RuntimeError, match="FIREBASE_AUTH_EMULATOR_HOST"):
        settings.validate_security()


def test_verified_email_is_enforced_when_enabled(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "real-skincare")
    monkeypatch.setenv("AUTH_REQUIRE_VERIFIED_EMAIL", "true")
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda *args, **kwargs: {"uid": "u1", "email": "u@example.com"})
    get_settings.cache_clear()
    try:
        with pytest.raises(HTTPException) as err:
            _verify_firebase_token("token")
        assert err.value.status_code == 403
    finally:
        get_settings.cache_clear()


def test_auth_disabled_user_is_not_admin(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("AUTH_REQUIRED", "false")
    monkeypatch.setenv("ALLOW_DEV_AUTH", "true")
    get_settings.cache_clear()
    try:
        user = get_current_user()
        assert user.uid == "anonymous"
        assert not user.is_admin
    finally:
        get_settings.cache_clear()


def test_check_failure_persists_generic_error(monkeypatch):
    from app.services.checks import create_check

    class BrokenAgent:
        def __init__(self, *args, **kwargs): pass
        def evaluate(self, **kwargs): raise RuntimeError("secret-dsn")
        def close(self): pass

    monkeypatch.setattr("app.services.checks.SkincareAgent", BrokenAgent)
    engine = _memory_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as db, pytest.raises(RuntimeError):
        create_check(db, query="test", user_id="u1", user_data=None)
    with Session(engine) as db:
        check = db.scalar(select(Check))
        event = db.scalar(select(CheckEvent).where(CheckEvent.event_type == "check_failed"))
        assert check.error == "Check evaluation failed"
        assert "secret-dsn" not in check.error
        assert event.payload["error"] == check.error


def test_bpom_javascript_url_not_marked_verified():
    class HalalFake:
        def search_bpom(self, query, limit):
            return [{"status": "verified", "nomor_reg": "NA123456789", "nama_produk": "Wardah UV Shield", "merk": "Wardah", "url": "javascript:alert(1)"}]

    class EvidenceFake:
        def add(self, *args, **kwargs): return None

    report = AgentReport(query="cek bpom wardah", intents=[], entities={})
    services = type("Services", (), {"halal": HalalFake(), "evidence": EvidenceFake()})()
    result = get_bpom(Product(name="UV Shield", brand="Wardah"), "wardah", report, services)
    assert result.status == "needs_review"
    assert result.evidence_url is None


def test_user_data_rejects_unknown_fields_and_long_barcode():
    with pytest.raises(ValidationError):
        CheckCreateRequest(query="ok", user_data={"admin": True})
    with pytest.raises(ValidationError):
        SelectCandidateRequest(selected_barcode="1" * 65)


def test_security_headers_present(monkeypatch):
    app = create_app()
    response = TestClient(app).get("/healthz")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_cors_allows_ocr_correction_and_exposes_retry_after():
    app = create_app()
    client = TestClient(app)
    response = client.options(
        "/api/v1/checks/ocr-scans/00000000-0000-0000-0000-000000000000",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert "PATCH" in response.headers["access-control-allow-methods"]
    actual = client.get("/healthz", headers={"Origin": "http://localhost:5173"})
    exposed = actual.headers["access-control-expose-headers"]
    assert "Retry-After" in exposed
    assert "X-Request-ID" in exposed


def test_auth_header_parsing(monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    get_settings.cache_clear()
    try:
        for header in (None, "Basic abc", "Bearer", "Bearer   "):
            with pytest.raises(HTTPException) as err:
                get_current_user(authorization=header)
            assert err.value.status_code == 401

        monkeypatch.setattr(
            "app.auth._verify_firebase_token",
            lambda token: AuthUser(uid="u1", claims={"token": token}),
        )
        user = get_current_user(authorization="bearer   token-123")
        assert user.uid == "u1"
        assert user.claims == {"token": "token-123"}
    finally:
        get_settings.cache_clear()


def test_admin_claims_parsing():
    assert _is_admin_claims({"admin": True})
    assert _is_admin_claims({"role": "admin"})
    assert not _is_admin_claims({"admin": "true"})
    assert not _is_admin_claims({"admin": False, "role": "user"})
    assert not _is_admin_claims({})
    assert not _is_admin_claims(None)


def test_emulator_host_settings_exported_for_sdk(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    get_settings.cache_clear()
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ENVIRONMENT=dev\n"
        "FIREBASE_PROJECT_ID=demo-project\n"
        "FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099\n",
        encoding="utf-8",
    )
    try:
        settings = Settings(_env_file=env_file)
        settings.validate_security()
        from firebase_admin import _auth_utils

        assert settings.firebase_auth_emulator_host == "127.0.0.1:9099"
        assert "FIREBASE_AUTH_EMULATOR_HOST" not in os.environ
        assert _auth_utils.is_emulated() is False
        _export_firebase_emulator_host(settings)
        assert os.environ["FIREBASE_AUTH_EMULATOR_HOST"] == "127.0.0.1:9099"
        assert _auth_utils.is_emulated() is True
    finally:
        os.environ.pop("FIREBASE_AUTH_EMULATOR_HOST", None)
        get_settings.cache_clear()


def test_verify_token_exports_emulator_host_before_sdk(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    settings = Settings(
        _env_file=None,
        environment="dev",
        firebase_project_id="demo-project",
        firebase_auth_emulator_host="127.0.0.1:9999",
        auth_require_verified_email=False,
    )
    monkeypatch.setattr("app.auth.get_settings", lambda: settings)
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())

    def fake_verify(token, check_revoked=False):
        assert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") == "127.0.0.1:9999"
        assert token == "emulator-token"
        return {"uid": "emu-user", "email": "emu@example.com", "email_verified": True}

    monkeypatch.setattr(firebase_auth, "verify_id_token", fake_verify)
    try:
        user = _verify_firebase_token("emulator-token")
        assert user.uid == "emu-user"
        assert user.email == "emu@example.com"
        assert user.email_verified is True
    finally:
        os.environ.pop("FIREBASE_AUTH_EMULATOR_HOST", None)


def test_dev_emulator_requires_project_id_and_host_port():
    missing_project = Settings(
        _env_file=None,
        environment="dev",
        firebase_auth_emulator_host="127.0.0.1:9099",
    )
    with pytest.raises(RuntimeError, match="FIREBASE_PROJECT_ID"):
        missing_project.validate_security()

    bad_host = Settings(
        _env_file=None,
        environment="dev",
        firebase_project_id="demo-project",
        firebase_auth_emulator_host="http://127.0.0.1:9099",
    )
    with pytest.raises(RuntimeError, match="host:port"):
        bad_host.validate_security()

    Settings(
        _env_file=None,
        environment="dev",
        firebase_project_id="demo-project",
        firebase_auth_emulator_host="127.0.0.1:9099",
    ).validate_security()


def test_validate_security_checks_credential_sources(tmp_path: Path):
    missing = Settings(
        _env_file=None,
        environment="dev",
        google_application_credentials=str(tmp_path / "missing.json"),
    )
    with pytest.raises(RuntimeError, match="GOOGLE_APPLICATION_CREDENTIALS"):
        missing.validate_security()

    broken = tmp_path / "broken.json"
    broken.write_text("{not-json", encoding="utf-8")
    invalid_json = Settings(
        _env_file=None,
        environment="dev",
        firebase_service_account_json=str(broken),
    )
    with pytest.raises(RuntimeError, match="FIREBASE_SERVICE_ACCOUNT_JSON"):
        invalid_json.validate_security()

    inline_bad = Settings(
        _env_file=None,
        environment="dev",
        firebase_service_account_json="{not-json",
    )
    with pytest.raises(RuntimeError, match="FIREBASE_SERVICE_ACCOUNT_JSON"):
        inline_bad.validate_security()

    array_file = tmp_path / "array.json"
    array_file.write_text("[]", encoding="utf-8")
    not_object = Settings(
        _env_file=None,
        environment="dev",
        firebase_service_account_json=str(array_file),
    )
    with pytest.raises(RuntimeError, match="JSON object"):
        not_object.validate_security()

    valid_file = tmp_path / "service-account.json"
    valid_file.write_text(
        json.dumps({"type": "service_account", "project_id": "demo"}),
        encoding="utf-8",
    )
    valid = Settings(
        _env_file=None,
        environment="production",
        firebase_project_id="demo-project",
        google_application_credentials=str(valid_file),
    )
    valid.validate_security()


def test_production_rejects_wildcard_cors_origin():
    with_wildcard = Settings(
        _env_file=None,
        environment="production",
        firebase_project_id="real-skincare",
        cors_origins="*",
    )
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        with_wildcard.validate_security()

    explicit = Settings(
        _env_file=None,
        environment="production",
        firebase_project_id="real-skincare",
        cors_origins="https://app.example.com",
    )
    explicit.validate_security()


def test_verified_email_required_by_default():
    assert Settings.model_fields["auth_require_verified_email"].default is True
    assert Settings.model_fields["firebase_check_revoked"].default is False


def test_firebase_init_error_returns_503_without_leaking_details(monkeypatch):
    import firebase_admin

    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "test-project")
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    monkeypatch.delenv("FIREBASE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    get_settings.cache_clear()

    def fail_get_app():
        raise ValueError("no app")

    def fail_initialize(*args, **kwargs):
        raise RuntimeError("secret-path")

    monkeypatch.setattr(firebase_admin, "get_app", fail_get_app)
    monkeypatch.setattr(firebase_admin, "initialize_app", fail_initialize)
    try:
        app = create_app()
        response = TestClient(app).get(
            "/api/v1/me", headers={"Authorization": "Bearer token"}
        )
        assert response.status_code == 503
        assert response.json()["detail"] == "Authentication service unavailable"
        assert "secret-path" not in response.text
    finally:
        get_settings.cache_clear()


def test_firebase_verify_errors_map_to_401_or_503(monkeypatch):
    import firebase_admin
    from firebase_admin import auth as firebase_auth

    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "test-project")
    monkeypatch.delenv("FIREBASE_AUTH_EMULATOR_HOST", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(firebase_admin, "get_app", lambda: object())
    try:
        token_errors = (
            firebase_auth.InvalidIdTokenError("bad"),
            firebase_auth.ExpiredIdTokenError("expired", None),
            firebase_auth.RevokedIdTokenError("revoked"),
            firebase_auth.UserDisabledError("disabled"),
            ValueError("bad token"),
        )
        for exc in token_errors:
            def _raise_token(*args, _exc=exc, **kwargs):
                raise _exc

            monkeypatch.setattr(firebase_auth, "verify_id_token", _raise_token)
            with pytest.raises(HTTPException) as err:
                _verify_firebase_token("token")
            assert err.value.status_code == 401
            assert err.value.detail == "Invalid or expired Firebase token"

        service_errors = (
            firebase_auth.CertificateFetchError("fetch failed", None),
            RuntimeError("secret-dsn"),
        )
        for exc in service_errors:
            def _raise_service(*args, _exc=exc, **kwargs):
                raise _exc

            monkeypatch.setattr(firebase_auth, "verify_id_token", _raise_service)
            with pytest.raises(HTTPException) as err:
                _verify_firebase_token("token")
            assert err.value.status_code == 503
            assert err.value.detail == "Authentication service unavailable"
            assert "secret" not in err.value.detail
    finally:
        get_settings.cache_clear()
