from __future__ import annotations

import logging
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.schemas import AgentReport, Evidence, HitlCandidate, HitlEvent, Product
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.models import ChatSession, Check, CheckEvent
from app.db.session import get_db
from app.main import create_app


def _make_client(monkeypatch, *, uid: str = "u1", is_admin: bool = False):
    get_settings.cache_clear()  # type: ignore[attr-defined]
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    tmp = Path(tempfile.mkdtemp())
    monkeypatch.setenv("AGENT_LOGS_DIR", str(tmp / "logs"))
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("AUTH_REQUIRED", "true")

    def _get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user] = lambda: AuthUser(uid=uid, is_admin=is_admin, claims={})
    return TestClient(app), TestingSessionLocal


class RecordingAgent:
    """Deterministic fake that records every evaluate() call."""

    calls: list[dict[str, Any]] = []

    def __init__(self, *args, **kwargs):
        pass

    def evaluate(
        self,
        query: str,
        user_data: dict[str, Any] | None = None,
        selected_barcode: str | None = None,
        context_product: Product | None = None,
        context_check_id: str | None = None,
        pending_compare: bool = False,
    ) -> AgentReport:
        self.calls.append(
            {
                "query": query,
                "selected_barcode": selected_barcode,
                "context_product": context_product,
                "context_check_id": context_check_id,
                "pending_compare": pending_compare,
            }
        )
        brand = context_product.brand if context_product else "Wardah"
        name = context_product.name if context_product else "Wardah Purifying Facial Wash"
        barcode = context_product.barcode if context_product else "111"
        if "bandingkan" in query.lower():
            return AgentReport(
                query=query,
                intents=["compare"],
                entities={"product_refs": [{"brand": "Wardah"}, {"brand": "Emina"}]},
                verdict={"overall_risk": "low"},
                comparison={"sides": [], "rows": [], "conclusion": "ok", "confidence": "low"},
                evidence=[Evidence(id="ev-compare", claim="compare", status="verified")],
            )
        if context_product and "halal" in query.lower():
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={"brand": brand, "product_name": name, "product_identity_source": "conversation_context"},
                product=context_product,
                verdict={"overall_risk": "low"},
                evidence=[Evidence(id="ev-halal", claim="halal", status="verified")],
            )
        entities = {"brand": brand, "product_name": name}
        if context_product is not None and "bandingkan" not in query.lower():
            entities["product_identity_source"] = "conversation_context"
        return AgentReport(
            query=query,
            intents=["check_halal"],
            entities=entities,
            product=Product(barcode=barcode, name=name, brand=brand),
            verdict={"overall_risk": "low"},
            evidence=[Evidence(id="ev-1", claim="halal", status="verified")],
        )

    def close(self):
        return None


def test_create_chat_creates_session_with_first_turn(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, _ = _make_client(monkeypatch)

    res = client.post("/api/v1/chats", json={"query": "Cek halal Wardah Purifying Facial Wash"})
    assert res.status_code == 201
    body = res.json()
    session = body["session"]
    turn = body["turn"]
    assert session["title"] == "Cek halal Wardah Purifying Facial Wash"
    assert turn["status"] == "completed"
    assert turn["report"]["verdict"]["overall_risk"] == "low"
    assert turn["reply"]
    assert turn["report"]["reply"] == turn["reply"]
    assert turn["report"]["reply_source"] == "template"
    assert isinstance(turn["follow_ups"], list)
    assert turn["context_check_id"] is None
    assert len(RecordingAgent.calls) == 1
    assert RecordingAgent.calls[0]["context_product"] is None


def test_recent_chats_and_detail_shape(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, SessionLocal = _make_client(monkeypatch)

    first = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    second = client.post("/api/v1/chats", json={"query": "Cek BPOM Emina B"}).json()
    client.post("/api/v1/checks", json={"query": "Cek halal Wardah standalone"})

    listing = client.get("/api/v1/chats?limit=1&offset=0")
    assert listing.status_code == 200
    data = listing.json()
    assert data["limit"] == 1
    assert data["offset"] == 0
    assert data["next_offset"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == second["session"]["id"]
    assert data["items"][0]["last_turn"]["query"] == "Cek BPOM Emina B"
    assert data["items"][0]["last_turn"]["reply"]
    assert "report" not in data["items"][0]["last_turn"]

    page2 = client.get("/api/v1/chats?limit=1&offset=1").json()
    assert page2["next_offset"] is None
    assert page2["items"][0]["id"] == first["session"]["id"]

    detail = client.get(f"/api/v1/chats/{first['session']['id']}")
    assert detail.status_code == 200
    turns = detail.json()["turns"]
    assert len(turns) == 1
    assert turns[0]["reply"]
    assert "report" not in turns[0]
    full = client.get(f"/api/v1/checks/{turns[0]['id']}")
    assert full.status_code == 200
    assert full.json()["report"]["verdict"]["overall_risk"] == "low"

    with SessionLocal() as db:
        standalone = db.query(Check).filter(Check.session_id.is_(None)).all()
        assert len(standalone) == 1


def test_recent_chats_lists_only_latest_turn_per_session(monkeypatch):
    client, SessionLocal = _make_client(monkeypatch, uid="u1")
    with SessionLocal() as db:
        session = ChatSession(user_id="u1", title="multi")
        db.add(session)
        db.flush()
        older = Check(
            user_id="u1",
            session_id=session.id,
            status="completed",
            query="Cek halal Wardah lama",
            report={"reply": "older", "follow_ups": [], "verdict": {"overall_risk": "low"}},
            verdict={"overall_risk": "low"},
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        newer = Check(
            user_id="u1",
            session_id=session.id,
            status="completed",
            query="Cek BPOM Emina baru",
            report={"reply": "newer", "follow_ups": [], "verdict": {"overall_risk": "low"}},
            verdict={"overall_risk": "low"},
            created_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
        )
        db.add_all([older, newer])
        db.commit()
        sid = str(session.id)
        newer_id = str(newer.id)

    data = client.get("/api/v1/chats").json()
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == sid
    assert data["items"][0]["last_turn"]["id"] == newer_id
    assert data["items"][0]["last_turn"]["query"] == "Cek BPOM Emina baru"
    assert data["items"][0]["last_turn"]["reply"] == "newer"


def test_follow_up_inherits_only_product_identity(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, SessionLocal = _make_client(monkeypatch)

    first = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    session_id = first["session"]["id"]
    before = client.get(f"/api/v1/chats/{session_id}").json()["updated_at"]

    follow = client.post(f"/api/v1/chats/{session_id}/messages", json={"query": "halal nggak?"})
    assert follow.status_code == 201
    turn = follow.json()["turn"]
    assert turn["context_check_id"] == first["turn"]["id"]
    assert turn["report"]["inherited_context"]["check_id"] == first["turn"]["id"]
    assert turn["report"]["inherited_context"]["product"]["brand"] == "Wardah"
    assert turn["report"]["evidence"][0]["id"] == "ev-halal"
    assert turn["report"]["evidence"][0]["id"] != first["turn"]["report"]["evidence"][0]["id"]

    assert RecordingAgent.calls[-1]["context_product"].brand == "Wardah"
    assert RecordingAgent.calls[-1]["context_product"].raw == {}
    with SessionLocal() as db:
        session = db.get(ChatSession, uuid.UUID(session_id))
        assert session.updated_at.isoformat() >= before

    safety = client.post(
        f"/api/v1/chats/{session_id}/messages",
        json={"query": "apakah produk ini aman untuk ibu bayi"},
    )
    assert safety.status_code == 201
    assert RecordingAgent.calls[-1]["context_product"].brand == "Wardah"

    # A message naming a different product must not inherit context.
    other = client.post(f"/api/v1/chats/{session_id}/messages", json={"query": "bandingkan Wardah vs Emina"})
    assert other.status_code == 201
    assert other.json()["turn"]["context_check_id"] is None
    assert RecordingAgent.calls[-1]["context_product"] is None


def test_chat_compare_clarification_continues_with_second_product(monkeypatch):
    class CompareAgent(RecordingAgent):
        def evaluate(
            self,
            query,
            user_data=None,
            selected_barcode=None,
            context_product=None,
            context_check_id=None,
            pending_compare=False,
        ):
            self.calls.append(
                {
                    "query": query,
                    "context_product": context_product,
                    "pending_compare": pending_compare,
                }
            )
            if pending_compare:
                return AgentReport(
                    query=query,
                    intents=["compare"],
                    entities={"compare_refs": [{"brand": "Wardah"}, {"brand": "Azarine"}]},
                    comparison={"sides": [], "rows": [], "conclusion": "ok", "confidence": "low"},
                    verdict={"overall_risk": "low"},
                )
            if "bandingkan" in query.lower():
                base = context_product.model_dump() if context_product else {}
                return AgentReport(
                    query=query,
                    intents=["compare"],
                    entities={"compare_base_ref": {
                        "raw": base.get("name"),
                        "brand": base.get("brand"),
                        "product_name": base.get("name"),
                        "barcode": base.get("barcode"),
                    }},
                    comparison={"sides": [], "rows": [], "conclusion": "?", "confidence": "low"},
                    missing_data=["compare_butuh_produk_pembanding"],
                    clarifications=["Mau bandingkan Wardah dengan produk apa?"],
                    verdict={"overall_risk": "insufficient_data"},
                )
            return super().evaluate(
                query, user_data, selected_barcode, context_product, context_check_id, pending_compare
            )

    CompareAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", CompareAgent)
    client, _ = _make_client(monkeypatch)

    first = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = first["session"]["id"]

    ask = client.post(f"/api/v1/chats/{sid}/messages", json={"query": "Bandingkan dengan produk lain"})
    assert ask.status_code == 201
    ask_turn = ask.json()["turn"]
    assert ask_turn["intents"] == ["compare"]
    assert ask_turn["reply"] == "Mau bandingkan Wardah dengan produk apa?"
    assert CompareAgent.calls[-1]["pending_compare"] is False
    assert CompareAgent.calls[-1]["context_product"].brand == "Wardah"

    answer = client.post(f"/api/v1/chats/{sid}/messages", json={"query": "Azarine sunscreen"})
    assert answer.status_code == 201
    assert CompareAgent.calls[-1]["pending_compare"] is True
    assert CompareAgent.calls[-1]["context_product"].brand == "Wardah"
    assert answer.json()["turn"]["intents"] == ["compare"]
    assert answer.json()["turn"]["reply"].startswith("Hasil bandingnya:")


def test_chat_ownership_is_strict_including_admin(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, _ = _make_client(monkeypatch, uid="owner")
    created = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = created["session"]["id"]
    check_id = created["turn"]["id"]

    for other_uid, is_admin in (("other", False), ("admin", True)):
        other_client, _ = _make_client(monkeypatch, uid=other_uid, is_admin=is_admin)
        assert other_client.get("/api/v1/chats").json()["items"] == []
        assert other_client.get(f"/api/v1/chats/{sid}").status_code == 404
        assert other_client.post(f"/api/v1/chats/{sid}/messages", json={"query": "halal?"}).status_code == 404
        assert other_client.get(f"/api/v1/checks/{check_id}").status_code == 404


def test_chat_hitl_resume_restores_context(monkeypatch):
    class HitlAgent(RecordingAgent):
        def evaluate(self, query, user_data=None, selected_barcode=None, context_product=None, context_check_id=None):
            super().evaluate(query, user_data, selected_barcode, context_product, context_check_id)
            if context_product and not selected_barcode:
                return AgentReport(
                    query=query,
                    intents=["check_halal"],
                    entities={"brand": context_product.brand, "product_identity_source": "conversation_context"},
                    hitl=HitlEvent(
                        status="pending",
                        candidates=[HitlCandidate(index=1, name=context_product.name, barcode="999")],
                    ),
                    missing_data=["kandidat_ambigu"],
                    verdict={"overall_risk": "insufficient_data"},
                )
            return super().evaluate(query, user_data, selected_barcode, context_product, context_check_id)

    monkeypatch.setattr("app.services.checks.SkincareAgent", HitlAgent)
    client, _ = _make_client(monkeypatch)
    first = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = first["session"]["id"]

    pending = client.post(f"/api/v1/chats/{sid}/messages", json={"query": "halal?"})
    assert pending.status_code == 201
    turn = pending.json()["turn"]
    assert turn["status"] == "pending_hitl"

    resumed = client.post(f"/api/v1/checks/{turn['id']}/select-candidate", json={"selected_barcode": "999"})
    assert resumed.status_code == 200
    report = resumed.json()["report"]
    assert report["inherited_context"]["check_id"] == first["turn"]["id"]
    assert report["hitl"]["status"] == "selected"
    assert RecordingAgent.calls[-1]["context_product"].brand == "Wardah"


def test_failed_turn_keeps_session_with_turn(monkeypatch, caplog):
    class FailingAgent(RecordingAgent):
        def evaluate(self, *args, **kwargs):
            raise RuntimeError("boom")

    monkeypatch.setattr("app.services.checks.SkincareAgent", FailingAgent)
    client, _ = _make_client(monkeypatch)
    with caplog.at_level(logging.ERROR):
        res = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"})
    assert res.status_code == 500
    body = res.json()
    assert body["detail"] == "Internal server error"
    assert body["error"]["code"] == "INTERNAL_ERROR"
    request_id = res.headers["x-request-id"]
    assert body["error"]["request_id"] == request_id
    assert "boom" not in res.text
    assert f"Chat turn evaluation failed request_id={request_id}" in caplog.text
    assert "Unhandled API error" not in caplog.text

    sessions = client.get("/api/v1/chats").json()["items"]
    assert len(sessions) == 1
    detail = client.get(f"/api/v1/chats/{sessions[0]['id']}").json()
    assert len(detail["turns"]) == 1
    assert detail["turns"][0]["status"] == "failed"


def test_chat_turns_carry_searched_source(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, _ = _make_client(monkeypatch)

    created = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = created["session"]["id"]
    assert created["turn"]["source"] == "searched"

    follow = client.post(f"/api/v1/chats/{sid}/messages", json={"query": "halal nggak?"}).json()
    assert follow["turn"]["source"] == "searched"

    listing = client.get("/api/v1/chats").json()["items"]
    assert listing[0]["last_turn"]["source"] == "searched"
    assert all(turn["source"] == "searched" for turn in client.get(f"/api/v1/chats/{sid}").json()["turns"])


def test_delete_chat_session_removes_turns_and_events(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, SessionLocal = _make_client(monkeypatch)

    first = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = first["session"]["id"]
    turn_ids = [first["turn"]["id"]]
    follow = client.post(f"/api/v1/chats/{sid}/messages", json={"query": "halal nggak?"}).json()
    turn_ids.append(follow["turn"]["id"])
    other = client.post("/api/v1/chats", json={"query": "Cek BPOM Emina B"}).json()
    standalone = client.post("/api/v1/checks", json={"query": "Cek halal Wardah standalone"}).json()

    res = client.delete(f"/api/v1/chats/{sid}")
    assert res.status_code == 200
    deleted = res.json()["deleted"]
    assert deleted["chat_sessions"] == 1
    assert deleted["checks"] == 2
    assert deleted["check_events"] >= 4

    assert client.get(f"/api/v1/chats/{sid}").status_code == 404
    assert client.post(f"/api/v1/chats/{sid}/messages", json={"query": "halal?"}).status_code == 404
    assert client.delete(f"/api/v1/chats/{sid}").status_code == 404

    chat_ids = {item["id"] for item in client.get("/api/v1/chats").json()["items"]}
    assert chat_ids == {other["session"]["id"]}
    check_ids = {item["id"] for item in client.get("/api/v1/checks").json()["items"]}
    assert not (set(turn_ids) & check_ids)
    assert standalone["id"] in check_ids

    with SessionLocal() as db:
        assert db.get(ChatSession, uuid.UUID(sid)) is None
        for turn_id in turn_ids:
            assert db.get(Check, uuid.UUID(turn_id)) is None
            assert db.query(CheckEvent).filter(CheckEvent.check_id == uuid.UUID(turn_id)).count() == 0


def test_delete_chat_session_is_owner_only_including_admin(monkeypatch):
    RecordingAgent.calls = []
    monkeypatch.setattr("app.services.checks.SkincareAgent", RecordingAgent)
    client, _ = _make_client(monkeypatch, uid="owner")
    created = client.post("/api/v1/chats", json={"query": "Cek halal Wardah A"}).json()
    sid = created["session"]["id"]

    for other_uid, is_admin in (("other", False), ("admin", True)):
        other_client, _ = _make_client(monkeypatch, uid=other_uid, is_admin=is_admin)
        assert other_client.delete(f"/api/v1/chats/{sid}").status_code == 404

    assert client.get(f"/api/v1/chats/{sid}").status_code == 200
    assert len(client.get(f"/api/v1/chats/{sid}").json()["turns"]) == 1
