from __future__ import annotations

import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.models import Check, OcrScan
from app.db.session import get_db
from app.main import create_app
from app.services.user_data import claim_guest_data
from app.services.ocr import OcrError
from app.services.ocr_storage import (
    cleanup_ocr_files,
    count_uploads,
    day_window,
    get_upload_quota,
)


def _make_client(monkeypatch, tmp_path: Path, *, limit: int = 2):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("OCR_UPLOAD_DAILY_LIMIT", str(limit))
    monkeypatch.setenv("OCR_FILE_RETENTION_DAYS", "30")
    monkeypatch.setenv("AGENT_LOGS_DIR", str(Path(tempfile.mkdtemp()) / "logs"))
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("AUTH_REQUIRED", "true")

    def fake_scan_upload(raw: bytes, settings=None):
        if raw == b"bad-image":
            raise OcrError("Invalid image")
        upload_id = uuid.uuid4()
        path = settings.ocr_upload_dir / f"{upload_id}.jpg"
        path.write_bytes(b"compressed")
        return {
            "id": upload_id,
            "storage_path": str(path),
            "media_type": "image/jpeg",
            "sha256": "a" * 64,
            "original_bytes": 4096,
            "stored_bytes": 512,
            "width": 2048,
            "height": 1024,
            "ocr_text": "Wardah label",
            "extracted": {"brand": "wardah"},
        }

    monkeypatch.setattr("app.services.checks.scan_upload", fake_scan_upload)

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def _get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = _get_db
    current: dict[str, Any] = {"uid": "uA"}
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid=current["uid"], is_admin=False, claims={}
    )
    return TestClient(app), TestingSessionLocal, upload_dir, current


def _upload(client: TestClient, raw: bytes = b"image", content_type: str = "image/jpeg"):
    return client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", raw, content_type)},
    )


def test_daily_quota_limits_successful_uploads_and_reports_remaining(monkeypatch, tmp_path):
    client, _, upload_dir, _ = _make_client(monkeypatch, tmp_path, limit=2)

    initial = client.get("/api/v1/checks/ocr-scans/quota")
    assert initial.status_code == 200
    assert initial.json()["limit"] == 2
    assert initial.json()["used"] == 0
    assert initial.json()["remaining"] == 2

    first = _upload(client)
    assert first.status_code == 200
    body = first.json()
    assert body["quota"]["used"] == 1
    assert body["quota"]["remaining"] == 1
    assert body["image"] == {
        "width": 2048,
        "height": 1024,
        "original_bytes": 4096,
        "stored_bytes": 512,
    }
    second = _upload(client)
    assert second.status_code == 200
    assert second.json()["quota"]["remaining"] == 0

    third = _upload(client)
    assert third.status_code == 429
    assert "Batas upload foto harian tercapai (2/hari)" in third.json()["detail"]
    retry_after = int(third.headers["Retry-After"])
    assert 1 <= retry_after <= 86400
    assert len(list(upload_dir.glob("*.jpg"))) == 2

    after = client.get("/api/v1/checks/ocr-scans/quota").json()
    assert after["used"] == 2
    assert after["remaining"] == 0
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_failed_upload_does_not_consume_quota(monkeypatch, tmp_path):
    client, _, upload_dir, _ = _make_client(monkeypatch, tmp_path, limit=1)
    get_settings.cache_clear()  # ensure env set before app already loaded above

    assert _upload(client, b"bad-image").status_code == 422
    assert _upload(client, content_type="image/gif").status_code == 415
    assert client.get("/api/v1/checks/ocr-scans/quota").json()["used"] == 0

    ok = _upload(client)
    assert ok.status_code == 200
    assert ok.json()["quota"]["used"] == 1
    assert _upload(client).status_code == 429
    assert len(list(upload_dir.glob("*.jpg"))) == 1
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_quota_uses_wib_calendar_day_and_is_per_user(monkeypatch, tmp_path):
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    # 2026-12-24 16:30 UTC = 2026-12-24 23:30 WIB; 17:30 UTC = 2026-12-25 00:30 WIB.
    late_wib = datetime(2026, 12, 24, 16, 30, tzinfo=timezone.utc)
    early_next = datetime(2026, 12, 24, 17, 30, tzinfo=timezone.utc)
    with SessionLocal() as db:
        for user_id, created_at in (
            ("uA", late_wib),
            ("uA", early_next),
            ("uB", late_wib),
        ):
            db.add(
                OcrScan(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    storage_path="",
                    media_type="image/jpeg",
                    sha256="a" * 64,
                    ocr_text="label",
                    extracted={},
                    corrections={},
                    created_at=created_at,
                )
            )
        db.commit()

        before_midnight = datetime(2026, 12, 24, 16, 45, tzinfo=timezone.utc)
        start, end = day_window(before_midnight)
        assert start == datetime(2026, 12, 23, 17, 0, tzinfo=timezone.utc)
        assert end == datetime(2026, 12, 24, 17, 0, tzinfo=timezone.utc)
        assert count_uploads(db, user_id="uA", now=before_midnight) == 1
        assert count_uploads(db, user_id="uB", now=before_midnight) == 1

        after_midnight = datetime(2026, 12, 24, 17, 10, tzinfo=timezone.utc)
        quota = get_upload_quota(db, user_id="uA", limit=10, now=before_midnight)
        assert quota["used"] == 1
        assert quota["remaining"] == 9
        assert quota["reset_at"] == "2026-12-24T17:00:00+00:00"
        assert count_uploads(db, user_id="uA", now=after_midnight) == 1
        assert count_uploads(db, user_id="uB", now=after_midnight) == 0
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_claimed_guest_scans_count_toward_account_quota(monkeypatch, tmp_path):
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with SessionLocal() as db:
        db.add(
            OcrScan(
                id=uuid.uuid4(),
                user_id="guest-uid",
                storage_path="",
                media_type="image/jpeg",
                sha256="a" * 64,
                ocr_text="label",
                extracted={},
                corrections={},
            )
        )
        db.commit()
        claim_guest_data(db, from_uid="guest-uid", to_uid="account-uid")
        assert count_uploads(db, user_id="account-uid") == 1
        assert count_uploads(db, user_id="guest-uid") == 0
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_cleanup_deletes_expired_files_but_keeps_ocr_text_and_prunes_orphans(monkeypatch, tmp_path):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(upload_dir))
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    now = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)

    def make_scan(name: str) -> tuple[uuid.UUID, Path]:
        file_path = upload_dir / name
        file_path.write_bytes(b"jpeg")
        return uuid.uuid4(), file_path

    with SessionLocal() as db:
        check = Check(user_id="uA", status="completed", query="q", intents=[], entities={})
        db.add(check)
        db.flush()
        expired_id, expired_path = make_scan("expired.jpg")
        recent_id, recent_path = make_scan("recent.jpg")
        orphan_id, orphan_path = make_scan("orphan.jpg")
        for scan_id, path, age, check_id in (
            (expired_id, expired_path, 40, check.id),
            (recent_id, recent_path, 1, check.id),
            (orphan_id, orphan_path, 10, None),
        ):
            db.add(
                OcrScan(
                    id=scan_id,
                    user_id="uA",
                    check_id=check_id,
                    storage_path=str(path),
                    media_type="image/jpeg",
                    sha256="a" * 64,
                    ocr_text=f"text-{scan_id}",
                    extracted={},
                    corrections={},
                    created_at=now - timedelta(days=age),
                )
            )
        db.commit()

        result = cleanup_ocr_files(db, now=now, retention_days=30)
        assert result == {"files_expired": 1, "orphans_deleted": 1, "files_deleted": 2}
        assert not expired_path.exists()
        assert not orphan_path.exists()
        assert recent_path.exists()
        expired = db.get(OcrScan, expired_id)
        assert expired is not None and expired.storage_path == "" and expired.ocr_text.startswith("text-")
        assert db.get(OcrScan, orphan_id) is None
        assert db.get(OcrScan, recent_id) is not None
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_quota_endpoint_requires_auth_when_auth_enabled(monkeypatch, tmp_path):
    client, _, _, _ = _make_client(monkeypatch, tmp_path)
    client.app.dependency_overrides.pop(get_current_user)
    assert client.get("/api/v1/checks/ocr-scans/quota").status_code == 401
    get_settings.cache_clear()  # type: ignore[attr-defined]
