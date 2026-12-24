from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.schemas import AgentReport, HitlCandidate, HitlEvent
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app


def _make_client(monkeypatch):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    # avoid writing logs during tests
    tmp = Path(tempfile.mkdtemp())
    monkeypatch.setenv("AGENT_LOGS_DIR", str(tmp / "logs"))

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="test-user", is_admin=False, claims={})
    return TestClient(app)


def test_create_check_and_get(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, intents=["check_halal"], entities={"brand": "wardah"}, verdict={"overall_risk": "unknown"})

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    client = _make_client(monkeypatch)

    resp = client.post("/api/v1/checks", json={"query": "cek halal wardah"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"completed", "needs_clarification"}
    assert body["query"] == "cek halal wardah"
    assert body["report"]["verdict"]["overall_risk"] == "unknown"

    get_resp = client.get(f"/api/v1/checks/{body['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == body["id"]

    events_resp = client.get(f"/api/v1/checks/{body['id']}/events")
    assert events_resp.status_code == 200
    types = [e["event_type"] for e in events_resp.json()["items"]]
    assert "check_created" in types
    assert "check_completed" in types


def test_list_checks_returns_only_current_user_history(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, intents=["check_halal"], verdict={"overall_risk": "unknown"})

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    client = _make_client(monkeypatch)
    first = client.post("/api/v1/checks", json={"query": "cek pertama"}).json()
    second = client.post("/api/v1/checks", json={"query": "cek kedua"}).json()

    history = client.get("/api/v1/checks?limit=1&offset=0")
    assert history.status_code == 200
    body = history.json()
    assert body["items"][0]["id"] in {first["id"], second["id"]}
    assert body["next_offset"] == 1
    assert "report" not in body["items"][0]
    next_page = client.get("/api/v1/checks?limit=1&offset=1").json()
    assert {body["items"][0]["id"], next_page["items"][0]["id"]} == {first["id"], second["id"]}
    assert next_page["next_offset"] is None

    app = client.app
    app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="other-user", is_admin=False, claims={})
    other_history = client.get("/api/v1/checks")
    assert other_history.status_code == 200
    assert other_history.json()["items"] == []


def test_create_check_pending_hitl_then_select_candidate(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            self.calls = 0

        def evaluate(self, query, user_data=None, selected_barcode=None):
            if not selected_barcode:
                return AgentReport(
                    query=query,
                    intents=["check_halal"],
                    entities={"brand": "wardah"},
                    hitl=HitlEvent(
                        status="pending",
                        candidates=[HitlCandidate(index=1, name="Wardah A", brand="Wardah", barcode="111")],
                        note="ambiguous",
                    ),
                    missing_data=["kandidat_ambigu"],
                    verdict={"overall_risk": "insufficient_data"},
                )
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={"brand": "wardah", "barcode": selected_barcode},
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    client = _make_client(monkeypatch)

    resp = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending_hitl"
    assert body["hitl"]["status"] == "pending"

    sel = client.post(f"/api/v1/checks/{body['id']}/select-candidate", json={"selected_barcode": "111"})
    assert sel.status_code == 200
    resumed = sel.json()
    assert resumed["status"] == "completed"
    assert resumed["hitl"]["status"] == "selected"
    assert resumed["verdict"]["overall_risk"] == "low"


def test_ocr_scan_correct_then_create_check(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            assert query == "cek halal bpom kandungan expired wardah UV Shield NA18231234567"
            assert user_data["ingredients_text"] == "Aqua, Niacinamide"
            assert user_data["expiry"] == "2027-06"
            assert user_data["pao"] == "12M"
            return AgentReport(query=query, verdict={"overall_risk": "unknown"})

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    monkeypatch.setattr(
        "app.services.checks.scan_upload",
        lambda raw, settings: {
            "id": __import__("uuid").uuid4(),
            "storage_path": "ignored.jpg",
            "media_type": "image/jpeg",
            "sha256": "a" * 64,
            "ocr_text": "Wardah label",
            "extracted": {
                "brand": "wardah",
                "ingredients_text": "Aqua",
                "bpom_number": "NA18231234567",
                "expiry": "2027-06",
                "pao_months": 12,
            },
        },
    )
    client = _make_client(monkeypatch)

    scan = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"not-read-by-fake", "image/jpeg")},
    )
    assert scan.status_code == 200
    scan_id = scan.json()["id"]

    corrected = client.patch(
        f"/api/v1/checks/ocr-scans/{scan_id}",
        json={"product_name": "UV Shield", "ingredients_text": "Aqua, Niacinamide"},
    )
    assert corrected.status_code == 200
    assert corrected.json()["corrections"]["product_name"] == "UV Shield"

    check = client.post(f"/api/v1/checks/ocr-scans/{scan_id}/checks")
    assert check.status_code == 200
    assert check.json()["status"] in {"completed", "needs_clarification"}

    reused = client.post(f"/api/v1/checks/ocr-scans/{scan_id}/checks")
    assert reused.status_code == 409
    assert reused.json()["detail"] == "OCR scan already linked to a check"


def test_cross_user_access_returns_404(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={"brand": "wardah"},
                hitl=HitlEvent(
                    status="pending",
                    candidates=[HitlCandidate(index=1, name="Wardah A", brand="Wardah", barcode="111")],
                    note="ambiguous",
                ),
                verdict={"overall_risk": "insufficient_data"},
            )

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    monkeypatch.setattr(
        "app.services.checks.scan_upload",
        lambda raw, settings: {
            "id": uuid.uuid4(),
            "storage_path": "ignored.jpg",
            "media_type": "image/jpeg",
            "sha256": "a" * 64,
            "ocr_text": "Wardah label",
            "extracted": {"brand": "wardah", "product_name": "UV Shield"},
        },
    )
    client = _make_client(monkeypatch)

    check = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert check.status_code == 200
    check_id = check.json()["id"]
    assert check.json()["status"] == "pending_hitl"

    scan = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"not-read-by-fake", "image/jpeg")},
    )
    assert scan.status_code == 200
    scan_id = scan.json()["id"]

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid="other-user", is_admin=False, claims={}
    )
    assert client.get(f"/api/v1/checks/{check_id}").status_code == 404
    assert client.get(f"/api/v1/checks/{check_id}/events").status_code == 404
    assert (
        client.post(
            f"/api/v1/checks/{check_id}/select-candidate",
            json={"selected_barcode": "111"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/checks/ocr-scans/{scan_id}",
            json={"product_name": "Other"},
        ).status_code
        == 404
    )
    assert client.post(f"/api/v1/checks/ocr-scans/{scan_id}/checks").status_code == 404


def test_history_source_marker_scanned_vs_searched(monkeypatch):
    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, verdict={"overall_risk": "unknown"})

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    monkeypatch.setattr(
        "app.services.checks.scan_upload",
        lambda raw, settings: {
            "id": uuid.uuid4(),
            "storage_path": "ignored.jpg",
            "media_type": "image/jpeg",
            "sha256": "a" * 64,
            "ocr_text": "Wardah label",
            "extracted": {"brand": "wardah"},
        },
    )
    client = _make_client(monkeypatch)

    scan = client.post(
        "/api/v1/checks/ocr-scans",
        files={"image": ("label.jpg", b"not-read-by-fake", "image/jpeg")},
    ).json()
    scanned = client.post(f"/api/v1/checks/ocr-scans/{scan['id']}/checks").json()
    searched = client.post("/api/v1/checks", json={"query": "cek wardah"}).json()

    items = {item["id"]: item["source"] for item in client.get("/api/v1/checks").json()["items"]}
    assert items[scanned["id"]] == "scanned"
    assert items[searched["id"]] == "searched"
    assert client.get(f"/api/v1/checks/{scanned['id']}").json()["source"] == "scanned"
    assert client.get(f"/api/v1/checks/{searched['id']}").json()["source"] == "searched"


def test_history_filter_halal_status(monkeypatch):
    verdicts = {
        "v": {"halal": "verified"},
        "n": {"halal": "not_found"},
        "u": {"halal": "unknown"},
        "c": {"scope": "compare", "halal": "per_side"},
        "e": {"overall_risk": "low"},
    }

    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, verdict=verdicts[query])

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    client = _make_client(monkeypatch)
    ids = {}
    for query in verdicts:
        ids[query] = client.post("/api/v1/checks", json={"query": query}).json()["id"]

    for status, expected in (("verified", "v"), ("not_found", "n"), ("unknown", "u")):
        res = client.get(f"/api/v1/checks?halal_status={status}")
        assert res.status_code == 200
        assert [item["id"] for item in res.json()["items"]] == [ids[expected]]

    assert len(client.get("/api/v1/checks").json()["items"]) == len(verdicts)
    assert client.get("/api/v1/checks?halal_status=per_side").status_code == 422
    assert client.get("/api/v1/checks?halal_status=bogus").status_code == 422


def test_history_filter_pagination_and_owner_scope(monkeypatch):
    verdicts = {"v1": {"halal": "verified"}, "v2": {"halal": "verified"}, "n": {"halal": "not_found"}}

    class FakeAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None):
            return AgentReport(query=query, verdict=verdicts[query])

        def close(self):
            return None

    monkeypatch.setattr("app.services.checks.SkincareAgent", FakeAgent)
    client = _make_client(monkeypatch)
    ids = {}
    for query in verdicts:
        ids[query] = client.post("/api/v1/checks", json={"query": query}).json()["id"]

    page1 = client.get("/api/v1/checks?halal_status=verified&limit=1&offset=0").json()
    assert len(page1["items"]) == 1
    assert page1["next_offset"] == 1
    page2 = client.get("/api/v1/checks?halal_status=verified&limit=1&offset=1").json()
    assert page2["next_offset"] is None
    assert {page1["items"][0]["id"], page2["items"][0]["id"]} == {ids["v1"], ids["v2"]}

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="other-user", is_admin=False, claims={})
    assert client.get("/api/v1/checks?halal_status=verified").json()["items"] == []
