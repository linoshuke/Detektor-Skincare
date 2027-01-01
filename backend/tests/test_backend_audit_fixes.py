from __future__ import annotations

import importlib.util
import io
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from rich.console import Console
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from agent import comparison, resolution, support, verdict
from agent.core import SkincareAgent
from agent.evidence import EvidenceCollector
from agent.llm import diagnostics
from agent.llm.config import GeminiConfig
from agent.llm.quota import QuotaStoreRouter, get_quota_store
from agent.schemas import (
    AgentReport,
    ComparisonSide,
    HitlCandidate,
    HitlEvent,
    IngredientAnalysis,
    Product,
)
from agent.tools.entities import extract_barcode
from agent.tools.intent import IntentClassifier
from tests.fakes import FakeHalal, FakeIngredients, FakeOBF
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db.models import ChatSession, Check, CheckEvent, LlmCall
from app.db.session import get_db
from app.main import create_app
from app.services import chats as chats_service
from app.services import checks as checks_service
from app.services.quota_store import SqliteQuotaStore
from app.services.runtime_stores import api_runtime_stores


def _file_engine(path: Path):
    return create_engine(
        f"sqlite+pysqlite:///{path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )


def _session_factory(engine, session_cls=Session):
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=session_cls)


def _quota_agent(usage_db: Path):
    class QuotaAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, **kwargs):
            router = QuotaStoreRouter(usage_db)
            decision, reservation_id = router.reserve(
                model="gemini-test",
                kind="generate",
                estimated_tokens=5,
                rpm=10,
                tpm=1_000,
                rpd=10,
                tpd=1_000,
            )
            assert decision.allowed
            assert reservation_id is not None
            router.record(
                model="gemini-test",
                kind="generate",
                status="ok",
                prompt_tokens=3,
                output_tokens=2,
                total_tokens=5,
                reservation_id=reservation_id,
            )
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={},
                product=Product(barcode="8998866200123", name="Wardah UV Shield", brand="Wardah"),
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    return QuotaAgent


def test_sqlite_quota_store_reserve_is_atomic_across_threads(tmp_path):
    engine = _file_engine(tmp_path / "quota.db")
    Base.metadata.create_all(engine)
    store = SqliteQuotaStore(engine)
    now = 1_700_000_000.0
    barrier = threading.Barrier(2)
    results: list[tuple[bool, str | None, int | None]] = []
    results_lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        decision, reservation_id = store.reserve(
            model="gemini-test",
            kind="generate",
            estimated_tokens=10,
            now_ts=now,
            rpm=1,
            tpm=1_000,
            rpd=10,
            tpd=1_000,
        )
        with results_lock:
            results.append((decision.allowed, decision.reason, reservation_id))

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert all(not thread.is_alive() for thread in threads)
    assert sum(1 for allowed, _reason, _rid in results if allowed) == 1
    assert sorted(reason or "" for _allowed, reason, _rid in results) == ["", "rpm_exceeded"]
    with Session(engine) as db:
        rows = db.scalars(select(LlmCall)).all()
        assert len(rows) == 1
        assert rows[0].status == "reserved"
        assert rows[0].total_tokens == 10


def test_api_runtime_stores_uses_sqlite_quota_store_on_api_engine(tmp_path):
    engine = _file_engine(tmp_path / "api.db")
    SessionLocal = _session_factory(engine)
    local_usage_db = tmp_path / "local-usage.db"

    with SessionLocal() as db:
        with api_runtime_stores(db):
            store = get_quota_store()
            assert isinstance(store, SqliteQuotaStore)
            router = QuotaStoreRouter(local_usage_db)
            decision, reservation_id = router.reserve(
                model="gemini-test",
                kind="generate",
                estimated_tokens=7,
                rpm=10,
                tpm=1_000,
                rpd=10,
                tpd=1_000,
            )
            assert decision.allowed
            assert reservation_id is not None
            router.record(
                model="gemini-test",
                kind="generate",
                status="ok",
                prompt_tokens=4,
                output_tokens=3,
                total_tokens=7,
                reservation_id=reservation_id,
            )

    with SessionLocal() as db:
        rows = db.scalars(select(LlmCall)).all()
        assert len(rows) == 1
        assert rows[0].status == "ok"
        assert rows[0].total_tokens == 7
    assert not local_usage_db.exists()


def test_admin_llm_endpoints_use_sqlite_quota_store(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "api.db")
    SessionLocal = _session_factory(engine)
    config = GeminiConfig(
        enabled=True,
        api_key="test-key",
        model="gemini-test",
        base_url="https://gemini.test",
        rpm=10,
        tpm=100_000,
        rpd=100,
        tpd=1_000_000,
        usage_db=str(tmp_path / "usage.db"),
    )

    class FakeResult:
        def as_dict(self):
            return {"ok": True, "status": "ok"}

    class FakeGeminiClient:
        def __init__(self, *, config, quota):
            self.config = config
            self.quota = quota

        def _call(self, kind: str):
            decision, reservation_id = self.quota.reserve(
                model=self.config.model,
                kind=kind,
                estimated_tokens=5,
                rpm=self.config.rpm,
                tpm=self.config.tpm,
                rpd=self.config.rpd,
                tpd=self.config.tpd,
            )
            assert decision.allowed
            self.quota.record(
                model=self.config.model,
                kind=kind,
                status="ok",
                prompt_tokens=3,
                output_tokens=2,
                total_tokens=5,
                reservation_id=reservation_id,
            )
            return FakeResult()

        def ping(self):
            return self._call("ping")

        def list_models(self):
            return self._call("list_models")

    monkeypatch.setattr(diagnostics, "load_config", lambda: config)
    monkeypatch.setattr(diagnostics, "GeminiClient", FakeGeminiClient)

    get_settings.cache_clear()
    app = create_app()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        uid="admin", email="admin@example.com", is_admin=True, claims={}
    )
    try:
        client = TestClient(app)
        ping = client.post("/api/v1/admin/llm/ping", json={})
        models = client.post("/api/v1/admin/llm/models", json={})
        status = client.get("/api/v1/admin/llm/status")
    finally:
        get_settings.cache_clear()

    assert ping.status_code == 200
    assert models.status_code == 200
    assert status.status_code == 200
    assert status.json()["usage"]["day_requests"] == 2
    with SessionLocal() as db:
        rows = db.scalars(select(LlmCall).order_by(LlmCall.id)).all()
        assert len(rows) == 2
        assert all(row.status == "ok" for row in rows)
        assert {row.kind for row in rows} == {"ping", "list_models"}
    assert not (tmp_path / "usage.db").exists()


def test_check_llm_quota_uses_api_sqlite_db(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "api.db")
    SessionLocal = _session_factory(engine)
    local_usage_db = tmp_path / "usage.db"
    monkeypatch.setattr(checks_service, "SkincareAgent", _quota_agent(local_usage_db))

    with SessionLocal() as db:
        check = checks_service.create_check(
            db, query="cek halal wardah uv shield", user_id="u1", user_data=None
        )
        assert check.status == "completed"

    with SessionLocal() as db:
        rows = db.scalars(select(LlmCall)).all()
        assert len(rows) == 1
        assert rows[0].status == "ok"
    assert not local_usage_db.exists()


def test_chat_llm_quota_uses_api_sqlite_db(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "api.db")
    SessionLocal = _session_factory(engine)
    local_usage_db = tmp_path / "usage.db"
    monkeypatch.setattr(checks_service, "SkincareAgent", _quota_agent(local_usage_db))
    session_id = uuid.uuid4()
    with SessionLocal() as db:
        db.add(ChatSession(id=session_id, user_id="u1", title="chat"))
        db.commit()

    with SessionLocal() as db:
        check = chats_service.create_turn(
            db, session_id=session_id, user_id="u1", query="cek halal wardah uv shield"
        )
        assert check.status == "completed"

    with SessionLocal() as db:
        rows = db.scalars(select(LlmCall)).all()
        assert len(rows) == 1
        assert rows[0].status == "ok"
    assert not local_usage_db.exists()


def test_migration_0007_backfills_event_seq_and_downgrades(tmp_path):
    engine = _file_engine(tmp_path / "migration.db")
    SessionLocal = _session_factory(engine)
    with SessionLocal() as db:
        with_events = Check(user_id="u1", query="with-events")
        without_events = Check(user_id="u1", query="without-events")
        db.add_all([with_events, without_events])
        db.flush()
        db.add_all(
            [
                CheckEvent(check_id=with_events.id, seq=1, event_type="first", payload={}),
                CheckEvent(check_id=with_events.id, seq=2, event_type="second", payload={}),
            ]
        )
        with_events_id = with_events.id
        without_events_id = without_events.id
        db.commit()

    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE checks DROP COLUMN event_seq"))

    path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0007_add_check_event_seq.py"
    spec = importlib.util.spec_from_file_location("migration_0007", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "0007_add_check_event_seq"
    assert module.down_revision == "0006_add_llm_call_key_id"

    with engine.begin() as conn:
        context = MigrationContext.configure(conn)
        with Operations.context(context):
            module.upgrade()

    with SessionLocal() as db:
        assert db.get(Check, with_events_id).event_seq == 2
        assert db.get(Check, without_events_id).event_seq == 0

    with engine.begin() as conn:
        context = MigrationContext.configure(conn)
        with Operations.context(context):
            module.downgrade()

    assert "event_seq" not in {column["name"] for column in inspect(engine).get_columns("checks")}


def test_add_event_assigns_increasing_seq_without_autoflush(tmp_path):
    engine = _file_engine(tmp_path / "checks.db")
    SessionLocal = _session_factory(engine)
    with SessionLocal() as db:
        check = Check(user_id="u1", query="q")
        db.add(check)
        db.commit()
        check_id = check.id

    with SessionLocal() as db:
        check = db.get(Check, check_id)
        first = checks_service.add_event(db, check, "first", {})
        second = checks_service.add_event(db, check, "second", {})
        assert (first.seq, second.seq) == (1, 2)
        db.commit()

    with SessionLocal() as db:
        events = checks_service.list_events(db, check_id)
        assert [event.seq for event in events] == [1, 2]
        assert db.get(Check, check_id).event_seq == 2


def test_add_event_serializes_concurrent_sessions(tmp_path):
    engine = _file_engine(tmp_path / "checks.db")
    SessionLocal = _session_factory(engine)
    with SessionLocal() as db:
        check = Check(user_id="u1", query="q")
        db.add(check)
        db.commit()
        check_id = check.id

    first_started = threading.Event()
    release_first = threading.Event()
    results: dict[str, object] = {}

    def first_writer() -> None:
        with SessionLocal() as db:
            check = db.get(Check, check_id)
            event = checks_service.add_event(db, check, "first", {})
            results["first_seq"] = event.seq
            first_started.set()
            assert release_first.wait(5)
            db.commit()

    def second_writer() -> None:
        assert first_started.wait(5)
        with SessionLocal() as db:
            check = db.get(Check, check_id)
            event = checks_service.add_event(db, check, "second", {})
            results["second_seq"] = event.seq
            db.commit()

    first = threading.Thread(target=first_writer, daemon=True)
    second = threading.Thread(target=second_writer, daemon=True)
    first.start()
    assert first_started.wait(5)
    second.start()
    time.sleep(0.2)
    release_first.set()
    first.join(10)
    second.join(10)

    assert not first.is_alive()
    assert not second.is_alive()
    assert (results["first_seq"], results["second_seq"]) == (1, 2)
    with SessionLocal() as db:
        assert [event.seq for event in checks_service.list_events(db, check_id)] == [1, 2]


def _failing_session_factory(engine, state: dict[str, bool]):
    class FailingSession(Session):
        pass

    def fail_commit(session):
        if state["armed"] and not state["failed"]:
            state["failed"] = True
            raise RuntimeError("commit boom")

    event.listen(FailingSession, "before_commit", fail_commit)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=FailingSession)
    return sessions, FailingSession, fail_commit


def test_create_check_commit_failure_rolls_back_and_persists_failure(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "checks.db")
    state = {"armed": False, "failed": False}
    SessionLocal, session_cls, listener = _failing_session_factory(engine, state)
    Base.metadata.create_all(engine)

    class CommitBoomAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, **kwargs):
            state["armed"] = True
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={},
                product=Product(barcode="1", name="Wardah UV Shield", brand="Wardah"),
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    monkeypatch.setattr(checks_service, "SkincareAgent", CommitBoomAgent)
    try:
        with SessionLocal() as db:
            with pytest.raises(RuntimeError, match="commit boom"):
                checks_service.create_check(db, query="q", user_id="u1", user_data=None)
    finally:
        event.remove(session_cls, "before_commit", listener)

    with SessionLocal() as db:
        check = db.scalar(select(Check))
        assert check.status == "failed"
        assert check.error == "Check evaluation failed"
        events = checks_service.list_events(db, check.id)
        assert [event.event_type for event in events] == ["check_created", "check_failed"]
        assert [event.seq for event in events] == [1, 2]


def test_select_candidate_commit_failure_rolls_back_and_persists_failure(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "checks.db")
    state = {"armed": False, "failed": False}
    SessionLocal, session_cls, listener = _failing_session_factory(engine, state)
    Base.metadata.create_all(engine)
    error: list[Exception] = []

    class PendingThenBoomAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, selected_barcode=None, **kwargs):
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
            state["armed"] = True
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={"brand": "wardah", "barcode": selected_barcode},
                product=Product(barcode=selected_barcode, name="Wardah A", brand="Wardah"),
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    monkeypatch.setattr(checks_service, "SkincareAgent", PendingThenBoomAgent)
    with SessionLocal() as db:
        check = checks_service.create_check(db, query="cek wardah", user_id="u1", user_data=None)
        assert check.status == "pending_hitl"
        check_id = check.id

    try:
        with SessionLocal() as db:
            with pytest.raises(RuntimeError, match="commit boom") as exc:
                checks_service.select_candidate(
                    db, check_id=check_id, selected_barcode="111", user_id="u1"
                )
            error.append(exc.value)
    finally:
        event.remove(session_cls, "before_commit", listener)

    assert isinstance(error[0], RuntimeError)
    with SessionLocal() as db:
        check = db.get(Check, check_id)
        assert check.status == "failed"
        events = checks_service.list_events(db, check_id)
        assert [event.event_type for event in events] == [
            "check_created",
            "check_completed",
            "candidate_selected",
            "check_failed",
        ]
        assert [event.seq for event in events] == [1, 2, 3, 4]


def test_chat_commit_failure_rolls_back_and_persists_failure(monkeypatch, tmp_path):
    engine = _file_engine(tmp_path / "chats.db")
    state = {"armed": False, "failed": False}
    SessionLocal, session_cls, listener = _failing_session_factory(engine, state)
    Base.metadata.create_all(engine)
    session_id = uuid.uuid4()
    with SessionLocal() as db:
        db.add(ChatSession(id=session_id, user_id="u1", title="chat"))
        db.commit()

    class CommitBoomAgent:
        def __init__(self, *args, **kwargs):
            pass

        def evaluate(self, query, user_data=None, **kwargs):
            state["armed"] = True
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities={},
                product=Product(barcode="1", name="Wardah UV Shield", brand="Wardah"),
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    monkeypatch.setattr(checks_service, "SkincareAgent", CommitBoomAgent)
    try:
        with SessionLocal() as db:
            with pytest.raises(RuntimeError, match="commit boom"):
                chats_service.create_turn(
                    db, session_id=session_id, user_id="u1", query="cek halal wardah"
                )
    finally:
        event.remove(session_cls, "before_commit", listener)

    with SessionLocal() as db:
        assert db.get(ChatSession, session_id) is not None
        check = db.scalar(select(Check).where(Check.session_id == session_id))
        assert check is not None
        assert check.status == "failed"
        assert check.error == "Check evaluation failed"
        events = checks_service.list_events(db, check.id)
        assert [event.event_type for event in events] == ["check_created", "check_failed"]
        assert [event.seq for event in events] == [1, 2]


def _agent(obf=None) -> SkincareAgent:
    return SkincareAgent(
        obf=obf or FakeOBF(),
        halal=FakeHalal(),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=False,
    )


def test_record_match_treats_brand_only_overlap_as_brand():
    product = Product(
        barcode="8998866200123",
        name="Wardah UV Shield Aqua Fresh Essence",
        brand="Wardah",
    )

    assert support.record_match(product, "Wardah", "Wardah") == "brand"
    assert support.record_match(product, "Wardah UV Shield", "Wardah") == "product"
    assert support.record_match(product, "wardah uv shield", "wardah") == "product"


def test_single_verdict_escalates_needs_review_ingredients_to_medium():
    report = AgentReport(
        query="cek kandungan wardah",
        intents=["check_product", "check_ingredients"],
        product=Product(barcode="1", name="Wardah UV Shield", brand="Wardah"),
        ingredients=[
            IngredientAnalysis(name="Unknown A", source="unknown"),
            IngredientAnalysis(name="Unknown B", source="unknown"),
            IngredientAnalysis(name="Niacinamide", source="local_model"),
        ],
    )

    result = verdict.build_single_verdict(report, EvidenceCollector())

    assert result["overall_risk"] == "medium"
    assert "sebagian besar komposisi belum dikenali; perlu review manual" in result["reasons"]


def test_resolution_marks_brand_only_query_as_ambiguous():
    candidate = Product(barcode="1", name="Wardah UV Shield", brand="Wardah")
    ambiguous, reasons = resolution._ambiguity(
        [(12, 0, candidate, True)], {"brand": "wardah"}, "wardah"
    )

    assert ambiguous is True
    assert "query hanya menyebut brand; varian belum spesifik" in reasons


def test_extract_barcode_rejects_price_and_date_like_numbers():
    assert extract_barcode("cek barcode 8997209270032") == "8997209270032"
    assert extract_barcode("harga 8997209270032") is None
    assert extract_barcode("expired 20270101") is None
    assert extract_barcode("tanggal lahir 19991231") is None
    assert extract_barcode("kode 20270101") is None
    assert extract_barcode("barcode 20270101") == "20270101"


def test_get_product_reports_only_error_when_obf_fails():
    error_report = _agent(FakeOBF(mode="error")).run(
        "cek barcode 8997209270032", auto_approve=True
    )
    missing_report = _agent(FakeOBF(mode="missing_barcode")).run(
        "cek barcode 8997209270032", auto_approve=True
    )

    assert "openbeautyfacts_error" in error_report.missing_data
    assert "detail_produk_tidak_ditemukan" not in error_report.missing_data
    assert "detail_produk_tidak_ditemukan" in missing_report.missing_data
    assert "openbeautyfacts_error" not in missing_report.missing_data


def test_comparison_rows_product_status_handles_missing_and_same():
    agent = _agent()
    services = agent._services()
    same = [
        ComparisonSide(label="A", product=Product(barcode="1", name="Wardah UV")),
        ComparisonSide(label="B", product=Product(barcode="2", name="Wardah UV")),
    ]
    different = [
        ComparisonSide(label="A", product=Product(barcode="1", name="Wardah UV")),
        ComparisonSide(label="B", product=Product(barcode="2", name="Azarine")),
    ]
    missing_product = [
        ComparisonSide(label="A", product=Product(barcode="1", name="Wardah UV")),
        ComparisonSide(label="B", product=None),
    ]
    missing_name = [
        ComparisonSide(label="A", product=Product(barcode="1", name=None)),
        ComparisonSide(label="B", product=Product(barcode="2", name="Azarine")),
    ]

    def product_row(sides):
        return next(
            row
            for row in comparison.comparison_rows(sides, services)
            if row.attribute == "product"
        )

    assert product_row(same).status == "same"
    assert product_row(different).status == "different"
    assert product_row(missing_product).status == "missing"
    assert product_row(missing_name).status == "missing"


def test_compare_resolution_reports_obf_error_for_search_and_barcode():
    agent = _agent(FakeOBF(mode="error"))
    report = AgentReport(query="bandingkan wardah dan azarine", intents=["compare"])

    comparison_report = agent._run_compare(
        [
            {"raw": "wardah", "product_name": "wardah"},
            {"raw": "barcode 0000000", "barcode": "0000000"},
        ],
        report,
        {},
        report.query,
    )

    assert comparison_report.sides[0].missing_data == ["openbeautyfacts_error"]
    assert comparison_report.sides[1].missing_data == ["openbeautyfacts_error"]


def test_intent_pao_expired_compare_drops_compare():
    classifier = IntentClassifier(model_path="missing-intent-model.joblib")

    assert "compare" not in classifier._rule_based("bandingkan pao dan expired wardah uv shield")
    assert "compare" not in classifier._rule_based("bandingkan kadaluarsa wardah uv shield")
    assert classifier._rule_based("bandingkan wardah dan emina") == ["compare"]
