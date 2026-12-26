from __future__ import annotations

import logging
import uuid
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services.inflight import acquire_inflight, release_inflight
from app.services.ocr import OcrServiceError

ORIGIN = "http://localhost:5173"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    yield
    get_settings.cache_clear()


def _make_app(monkeypatch, *, user: AuthUser | None = None):
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.setenv("CORS_ORIGINS", ORIGIN)
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MINUTE", "1000")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MINUTE", "1000")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_HOUR", "1000")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_DAY", "1000")
    monkeypatch.setenv("RATE_LIMIT_RUN_GLOBAL_PER_MINUTE", "1000")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    if user is not None:
        app.dependency_overrides[get_current_user] = lambda: user
    return app, engine


def _assert_envelope(response, *, status: int, code: str) -> dict:
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"detail", "error"}
    assert isinstance(body["detail"], str) and body["detail"]
    error = body["error"]
    assert error["code"] == code
    request_id = response.headers["x-request-id"]
    assert len(request_id) == 32
    assert error["request_id"] == request_id
    return body


def test_http_errors_share_envelope_and_server_generates_request_id(monkeypatch):
    app, _ = _make_app(monkeypatch)
    client = TestClient(app, raise_server_exceptions=False)

    unauthorized = client.get(
        "/api/v1/me",
        headers={"X-Request-ID": "spoofed-by-client", "Origin": ORIGIN},
    )
    body = _assert_envelope(unauthorized, status=401, code="UNAUTHENTICATED")
    assert body["detail"] == "Missing Authorization header"
    assert unauthorized.headers["x-request-id"] != "spoofed-by-client"
    assert unauthorized.headers["access-control-allow-origin"] == ORIGIN
    exposed = unauthorized.headers["access-control-expose-headers"]
    assert "Retry-After" in exposed
    assert "X-Request-ID" in exposed
    assert unauthorized.headers["x-content-type-options"] == "nosniff"
    assert unauthorized.headers["cache-control"] == "no-store"
    assert unauthorized.headers["content-type"].startswith("application/json")

    missing = client.get("/api/v1/does-not-exist")
    missing_body = _assert_envelope(missing, status=404, code="NOT_FOUND")
    assert missing_body["detail"] == "Not Found"
    assert missing.headers["x-request-id"] != unauthorized.headers["x-request-id"]

    wrong_method = client.delete("/healthz")
    _assert_envelope(wrong_method, status=405, code="METHOD_NOT_ALLOWED")
    assert "GET" in wrong_method.headers["allow"]

    healthy = client.get("/healthz")
    assert healthy.status_code == 200
    assert len(healthy.headers["x-request-id"]) == 32


def test_forbidden_keeps_specific_detail_and_code(monkeypatch):
    app, _ = _make_app(
        monkeypatch,
        user=AuthUser(uid="u-non-admin", is_admin=False, claims={}),
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get("/api/v1/admin/llm/status")
    body = _assert_envelope(response, status=403, code="FORBIDDEN")
    assert body["detail"] == "Admin privileges required"


def test_validation_errors_are_sanitized(monkeypatch):
    app, _ = _make_app(monkeypatch, user=AuthUser(uid="u-validation", claims={}))
    client = TestClient(app, raise_server_exceptions=False)

    oversized_value = "q" * 1001
    too_long = client.post("/api/v1/checks", json={"query": oversized_value})
    body = _assert_envelope(too_long, status=422, code="VALIDATION_ERROR")
    assert oversized_value[:100] not in too_long.text
    fields = body["error"]["fields"]
    assert fields and fields[0]["loc"] == "body.query"
    assert fields[0]["type"] == "string_too_long"
    assert set(fields[0]) == {"loc", "message", "type"}

    blank = client.post("/api/v1/checks", json={"query": "   "})
    blank_body = _assert_envelope(blank, status=422, code="VALIDATION_ERROR")
    assert "query must not be blank" in blank_body["detail"]

    extra = client.post(
        "/api/v1/checks",
        json={"query": "cek wardah", "user_data": {"admin": True}},
    )
    extra_body = _assert_envelope(extra, status=422, code="VALIDATION_ERROR")
    assert extra_body["error"]["fields"][0]["loc"] == "body.user_data.admin"

    malformed = client.post(
        "/api/v1/checks",
        content='{"query": "secret-raw-body"',
        headers={"Content-Type": "application/json"},
    )
    malformed_body = _assert_envelope(malformed, status=422, code="VALIDATION_ERROR")
    assert "secret-raw-body" not in malformed.text
    assert malformed_body["error"]["fields"][0]["loc"].startswith("body")

    invalid_uuid = client.get("/api/v1/checks/not-a-uuid")
    invalid_body = _assert_envelope(invalid_uuid, status=422, code="VALIDATION_ERROR")
    assert invalid_body["error"]["fields"][0]["loc"] == "path.check_id"

    many = client.post(
        "/api/v1/checks",
        json={"query": "cek wardah", "user_data": {f"extra{i}": i for i in range(25)}},
    )
    many_body = _assert_envelope(many, status=422, code="VALIDATION_ERROR")
    assert len(many_body["error"]["fields"]) == 20
    assert many_body["detail"].endswith("(+24 more)")


def test_inflight_429_has_retry_after(monkeypatch):
    user = AuthUser(uid=f"u-inflight-{uuid.uuid4().hex}", claims={})
    monkeypatch.setenv("MAX_INFLIGHT_PER_USER", "1")
    monkeypatch.setenv("MAX_INFLIGHT_GLOBAL", "16")
    app, _ = _make_app(monkeypatch, user=user)
    client = TestClient(app, raise_server_exceptions=False)

    subject = f"user:{user.uid}"
    acquire_inflight(subject, 1, 16)
    try:
        response = client.post("/api/v1/checks", json={"query": "cek wardah"})
    finally:
        release_inflight(subject)

    body = _assert_envelope(response, status=429, code="RATE_LIMITED")
    assert body["detail"] == "Too many concurrent requests"
    assert response.headers["retry-after"] == "1"


def test_ocr_service_failure_returns_503_without_leaking(monkeypatch, tmp_path: Path):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("OCR_UPLOAD_DAILY_LIMIT", "2")
    app, _ = _make_app(monkeypatch, user=AuthUser(uid=f"u-ocr-{uuid.uuid4().hex}", claims={}))
    client = TestClient(app, raise_server_exceptions=False)

    def broken_scan_upload(raw: bytes, settings=None):
        raise OcrServiceError("tesseract stderr: /secret/internal/path")

    monkeypatch.setattr("app.services.checks.scan_upload", broken_scan_upload)

    response = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"jpeg-bytes", "image/jpeg")},
    )
    body = _assert_envelope(response, status=503, code="SERVICE_UNAVAILABLE")
    assert body["detail"] == "OCR service unavailable"
    assert "secret/internal/path" not in response.text
    assert "tesseract" not in response.text.lower()

    quota = client.get("/api/v1/checks/ocr-scans/quota")
    assert quota.status_code == 200
    assert quota.json()["used"] == 0

    def broken_unexpected(raw: bytes, settings=None):
        raise ValueError("unexpected-internal-detail")

    monkeypatch.setattr("app.services.checks.scan_upload", broken_unexpected)
    unexpected = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"jpeg-bytes", "image/jpeg")},
    )
    unexpected_body = _assert_envelope(unexpected, status=500, code="INTERNAL_ERROR")
    assert unexpected_body["detail"] == "Internal server error"
    assert "unexpected-internal-detail" not in unexpected.text


def test_admin_upstream_error_is_sanitized(monkeypatch, caplog):
    app, _ = _make_app(
        monkeypatch,
        user=AuthUser(uid="u-admin", is_admin=True, claims={}),
    )
    client = TestClient(app, raise_server_exceptions=False)

    class FakeFirebaseAuth:
        def list_users(self, **kwargs):
            raise ValueError("upstream-internal-secret")

    monkeypatch.setattr(
        "app.routers.admin._ensure_firebase_app",
        lambda settings: (None, FakeFirebaseAuth(), None),
    )

    with caplog.at_level(logging.WARNING, logger="app.routers.admin"):
        response = client.get("/api/v1/admin/users?page_token=secret-token")

    body = _assert_envelope(response, status=400, code="BAD_REQUEST")
    assert body["detail"] == "Invalid page token"
    assert "upstream-internal-secret" not in response.text
    assert "secret-token" not in response.text
    assert "Firebase list_users rejected request" in caplog.text
    assert "secret-token" not in caplog.text


def test_unhandled_error_returns_json_500_with_headers_and_log(monkeypatch, caplog):
    app, _ = _make_app(monkeypatch, user=AuthUser(uid="u-boom", claims={}))

    def broken_db():
        raise RuntimeError("secret-dsn")
        yield

    app.dependency_overrides[get_db] = broken_db
    client = TestClient(app, raise_server_exceptions=False)

    with caplog.at_level(logging.ERROR, logger="app.errors"):
        response = client.get(
            "/api/v1/checks?query=rahasia-query",
            headers={"Origin": ORIGIN},
        )

    body = _assert_envelope(response, status=500, code="INTERNAL_ERROR")
    assert body["detail"] == "Internal server error"
    assert "secret-dsn" not in response.text
    assert "Traceback" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["access-control-allow-origin"] == ORIGIN

    request_id = response.headers["x-request-id"]
    assert f"Unhandled API error request_id={request_id}" in caplog.text
    assert "method=GET" in caplog.text
    assert "path=/api/v1/checks" in caplog.text
    assert "secret-dsn" in caplog.text
    assert "rahasia-query" not in caplog.text


def test_explicit_500_detail_is_sanitized(monkeypatch):
    app, _ = _make_app(monkeypatch)

    @app.get("/_test/leak-500")
    def leak_500():
        raise HTTPException(status_code=500, detail="secret-internal-detail")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/_test/leak-500")
    body = _assert_envelope(response, status=500, code="INTERNAL_ERROR")
    assert body["detail"] == "Internal server error"
    assert "secret-internal-detail" not in response.text
