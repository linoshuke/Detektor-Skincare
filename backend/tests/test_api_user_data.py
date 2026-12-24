from __future__ import annotations

import tempfile
import uuid
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.schemas import AgentReport
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.models import Check, CheckEvent, ExternalCache, OcrScan
from app.db.session import get_db
from app.main import create_app


class FakeAgent:
    def __init__(self, *args, **kwargs):
        pass

    def evaluate(self, query, user_data=None, selected_barcode=None, **kwargs):
        return AgentReport(query=query, verdict={"overall_risk": "low", "halal": "verified"})

    def close(self):
        return None


def _make_client(monkeypatch, tmp_path: Path):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("OCR_UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("AGENT_LOGS_DIR", str(Path(tempfile.mkdtemp()) / "logs"))
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("AUTH_REQUIRED", "true")

    def fake_scan_upload(raw: bytes, settings=None):
        upload_id = uuid.uuid4()
        path = settings.ocr_upload_dir / f"{upload_id}.jpg"
        path.write_bytes(raw or b"fake-image")
        return {
            "id": upload_id,
            "storage_path": str(path),
            "media_type": "image/jpeg",
            "sha256": "a" * 64,
            "ocr_text": "Wardah label",
            "extracted": {"brand": "wardah", "product_name": "UV Shield"},
        }

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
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

    def _current_user():
        return AuthUser(uid=current["uid"], is_admin=False, claims={})

    app.dependency_overrides[get_current_user] = _current_user
    return TestClient(app), TestingSessionLocal, upload_dir, current


def _upload_scan(client: TestClient) -> str:
    res = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"fake-image", "image/jpeg")},
    )
    assert res.status_code == 200
    return res.json()["id"]


def test_delete_my_data_wipes_only_current_user_data(monkeypatch, tmp_path):
    client, SessionLocal, upload_dir, current = _make_client(monkeypatch, tmp_path)

    # User A: text check, chat session + turn, linked OCR scan, unlinked OCR scan.
    client.post("/api/v1/checks", json={"query": "cek wardah"})
    client.post("/api/v1/chats", json={"query": "cek halal wardah"})
    scan_a1 = _upload_scan(client)
    client.post(f"/api/v1/checks/ocr-scans/{scan_a1}/checks")
    _upload_scan(client)

    with SessionLocal() as db:
        a_files = [Path(p[0]) for p in db.query(OcrScan.storage_path).filter(OcrScan.user_id == "uA").all()]
        assert len(a_files) == 2
        assert all(p.is_file() for p in a_files)
        a_event_count = db.query(CheckEvent).join(Check, CheckEvent.check_id == Check.id).filter(Check.user_id == "uA").count()

    # User B: check, chat session + turn, OCR scan + file.
    current["uid"] = "uB"
    b_check = client.post("/api/v1/checks", json={"query": "cek emina"}).json()["id"]
    b_conversation = client.post("/api/v1/chats", json={"query": "cek bpom emina"}).json()
    b_chat = b_conversation["session"]["id"]
    b_turn = b_conversation["turn"]["id"]
    _upload_scan(client)
    with SessionLocal() as db:
        b_files = [Path(p[0]) for p in db.query(OcrScan.storage_path).filter(OcrScan.user_id == "uB").all()]
        assert len(b_files) == 1
        assert b_files[0].is_file()

    # Legacy null-owner row and global cache must survive.
    with SessionLocal() as db:
        legacy = Check(user_id=None, status="completed", query="legacy", verdict={"halal": "verified"})
        db.add(legacy)
        db.flush()
        db.add(CheckEvent(check_id=legacy.id, seq=1, event_type="check_created", payload={}))
        db.add(ExternalCache(key="shared-key", ts=1.0, value={"ok": True}))
        db.commit()
        legacy_id = legacy.id

    current["uid"] = "uA"
    res = client.delete("/api/v1/me/data")
    assert res.status_code == 200
    assert res.json()["deleted"] == {
        "checks": 3,
        "check_events": a_event_count,
        "chat_sessions": 1,
        "ocr_scans": 2,
        "ocr_files": 2,
    }

    assert client.get("/api/v1/checks").json()["items"] == []
    assert client.get("/api/v1/chats").json()["items"] == []
    assert all(not p.exists() for p in a_files)

    with SessionLocal() as db:
        assert db.query(Check).filter(Check.user_id == "uA").count() == 0
        assert db.query(CheckEvent).join(Check, CheckEvent.check_id == Check.id).filter(Check.user_id == "uA").count() == 0
        assert db.query(OcrScan).filter(OcrScan.user_id == "uA").count() == 0
        assert db.get(Check, legacy_id) is not None
        assert db.query(CheckEvent).filter(CheckEvent.check_id == legacy_id).count() == 1
        assert db.get(ExternalCache, "shared-key") is not None

    current["uid"] = "uB"
    assert {item["id"] for item in client.get("/api/v1/checks").json()["items"]} == {b_check, b_turn}
    assert [item["id"] for item in client.get("/api/v1/chats").json()["items"]] == [b_chat]
    assert b_files[0].is_file()

    current["uid"] = "uA"
    second = client.delete("/api/v1/me/data")
    assert second.status_code == 200
    assert all(v == 0 for v in second.json()["deleted"].values())


def test_delete_my_data_skips_missing_and_outside_files(monkeypatch, tmp_path):
    client, SessionLocal, upload_dir, _ = _make_client(monkeypatch, tmp_path)
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"outside")

    with SessionLocal() as db:
        db.add(
            OcrScan(
                id=uuid.uuid4(),
                user_id="uA",
                storage_path=str(outside),
                media_type="image/jpeg",
                sha256="a" * 64,
                ocr_text="outside",
                extracted={},
                corrections={},
            )
        )
        db.add(
            OcrScan(
                id=uuid.uuid4(),
                user_id="uA",
                storage_path=str(upload_dir / "missing.jpg"),
                media_type="image/jpeg",
                sha256="b" * 64,
                ocr_text="missing",
                extracted={},
                corrections={},
            )
        )
        db.commit()

    res = client.delete("/api/v1/me/data")
    assert res.status_code == 200
    assert res.json()["deleted"]["ocr_scans"] == 2
    assert res.json()["deleted"]["ocr_files"] == 0
    assert outside.is_file()
    with SessionLocal() as db:
        assert db.query(OcrScan).filter(OcrScan.user_id == "uA").count() == 0


def test_delete_my_data_requires_auth(monkeypatch, tmp_path):
    client, _, _, _ = _make_client(monkeypatch, tmp_path)
    client.app.dependency_overrides.pop(get_current_user)
    assert client.delete("/api/v1/me/data").status_code == 401

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="", claims={})
    assert client.delete("/api/v1/me/data").status_code == 401
