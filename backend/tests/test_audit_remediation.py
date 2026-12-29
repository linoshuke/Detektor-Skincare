from __future__ import annotations

import asyncio
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

import agent.cache as cache_mod
import agent.tools.halal as halal_mod
from agent.llm.client import GeminiClient
from agent.llm.config import GeminiConfig, fingerprint_key
from agent.llm.quota import QuotaDecision, QuotaSnapshot, QuotaStore
from agent.schemas import AgentReport, Product
from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.base import Base
from app.db import session as db_session
from app.db.models import ChatSession, Check, OcrScan
from app.db.session import get_db
from app.main import create_app
from app.services import chats as chats_service
from app.services import check_reaper
from app.services import checks as checks_service
from app.services import ocr_storage, rate_limit
from app.services.rate_limit import enforce_api_limits, resolve_client_ip

_CLEANUP_SENTINEL = -1_000_000_000.0


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_http_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_mod, "CACHE_DB", tmp_path / "http_cache.db")


def _llm_config(tmp_path, **overrides) -> GeminiConfig:
    base = dict(
        enabled=True,
        api_key="key-one",
        model="gemini-3.5-flash-lite",
        base_url="https://gemini.test/v1beta",
        rpm=10,
        tpm=100_000,
        rpd=100,
        tpd=1_000_000,
        max_output_tokens=64,
        temperature=0.0,
        timeout_s=5.0,
        max_retries=0,
        usage_db=str(tmp_path / "usage.db"),
    )
    base.update(overrides)
    return GeminiConfig(**base)


def _ok_gemini_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": "OK"}]}}],
            "usageMetadata": {
                "promptTokenCount": 5,
                "candidatesTokenCount": 2,
                "totalTokenCount": 7,
            },
        },
    )


def _snapshot(*, key_id: str = "") -> QuotaSnapshot:
    return QuotaSnapshot(
        day="2026-12-29",
        minute_requests=0,
        minute_tokens=0,
        day_requests=0,
        day_tokens=0,
        rpm=10,
        tpm=0,
        rpd=0,
        tpd=0,
        key_id=key_id,
    )


def _memory_session_factory():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def test_quota_reserve_holds_slot_before_record(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    now = 1_700_000_000.0
    decision, reservation_id = store.reserve(
        model="gemini-3.5-flash-lite",
        kind="generate",
        estimated_tokens=10,
        now_ts=now,
        rpm=1,
        tpm=1_000,
        rpd=10,
        tpd=1_000,
    )
    assert decision.allowed is True
    assert reservation_id is not None
    reserved = store.snapshot(now_ts=now, rpm=1, tpm=1_000, rpd=10, tpd=1_000)
    assert reserved.minute_requests == 1
    assert reserved.day_tokens == 10

    denied, denied_id = store.reserve(
        model="gemini-3.5-flash-lite",
        kind="generate",
        estimated_tokens=10,
        now_ts=now,
        rpm=1,
        tpm=1_000,
        rpd=10,
        tpd=1_000,
    )
    assert denied.allowed is False
    assert denied.reason == "rpm_exceeded"
    assert denied_id is None

    store.record(
        model="gemini-3.5-flash-lite",
        kind="generate",
        status="ok",
        prompt_tokens=2,
        output_tokens=3,
        total_tokens=7,
        now_ts=now + 1,
        reservation_id=reservation_id,
    )
    recorded = store.snapshot(now_ts=now + 1, rpm=1, tpm=1_000, rpd=10, tpd=1_000)
    assert recorded.minute_requests == 1
    assert recorded.day_tokens == 7


def test_quota_reserve_is_atomic_across_threads(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    now = 1_700_000_000.0
    workers = 8
    barrier = threading.Barrier(workers)

    def reserve_one(_index: int):
        barrier.wait()
        decision, reservation_id = store.reserve(
            model="m",
            kind="generate",
            estimated_tokens=10,
            now_ts=now,
            rpm=1,
            tpm=1_000,
            rpd=100,
            tpd=10_000,
        )
        return decision.allowed, decision.reason, reservation_id

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(reserve_one, range(workers)))

    allowed = [item for item in results if item[0]]
    denied = [item for item in results if not item[0]]
    assert len(allowed) == 1
    assert allowed[0][2] is not None
    assert len(denied) == workers - 1
    assert all(item[1] == "rpm_exceeded" and item[2] is None for item in denied)
    snapshot = store.snapshot(now_ts=now, rpm=1, tpm=1_000, rpd=100, tpd=10_000)
    assert snapshot.minute_requests == 1


def test_gemini_generate_reserves_quota_atomically(tmp_path):
    calls: list[str | None] = []
    calls_lock = threading.Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        with calls_lock:
            calls.append(request.headers.get("x-goog-api-key"))
        time.sleep(0.2)
        return _ok_gemini_response()

    cfg = _llm_config(tmp_path, rpm=1, max_retries=0)
    store = QuotaStore(cfg.usage_db)
    client = GeminiClient(
        config=cfg,
        quota=store,
        transport=httpx.MockTransport(handler),
    )
    barrier = threading.Barrier(2)

    def generate_one(_index: int):
        barrier.wait()
        return client.generate("hello")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(generate_one, range(2)))

    assert calls == ["key-one"]
    ok = [result for result in results if result.ok]
    denied = [result for result in results if not result.ok]
    assert len(ok) == 1
    assert len(denied) == 1
    assert denied[0].status == "quota_blocked"
    snapshot = QuotaStore(cfg.usage_db).snapshot(
        rpm=1, tpm=100_000, rpd=100, tpd=1_000_000
    )
    assert snapshot.minute_requests == 1
    assert snapshot.day_requests == 1


def test_gemini_generate_rotates_key_when_reserve_denied(tmp_path):
    class RaceQuota:
        def __init__(self):
            self.reserved: list[str] = []
            self.records: list[dict] = []

        def estimate_tokens(self, prompt: str, max_output_tokens: int = 0) -> int:
            return 20

        def check(self, *, key_id: str = "", **_kwargs):
            return QuotaDecision(True, None, None, _snapshot(key_id=key_id))

        def reserve(self, *, key_id: str = "", **kwargs):
            self.reserved.append(key_id)
            if key_id == fingerprint_key("key-one"):
                return QuotaDecision(False, "rpm_exceeded", 60, _snapshot(key_id=key_id)), None
            return QuotaDecision(True, None, None, _snapshot(key_id=key_id)), 42

        def record(self, **kwargs):
            self.records.append(kwargs)

    seen_keys: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_keys.append(request.headers.get("x-goog-api-key"))
        return _ok_gemini_response()

    quota = RaceQuota()
    cfg = _llm_config(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(
        config=cfg,
        quota=quota,
        transport=httpx.MockTransport(handler),
    )
    result = client.generate("hello")

    assert result.ok is True
    assert seen_keys == ["key-two"]
    assert quota.reserved == [fingerprint_key("key-one"), fingerprint_key("key-two")]
    assert len(quota.records) == 1
    assert quota.records[0]["reservation_id"] == 42
    assert quota.records[0]["status"] == "ok"


def test_halal_client_creates_shared_client_eagerly():
    client = halal_mod.HalalClient(base_url="https://api.test", api_key="k")
    try:
        assert client._shared_client is not None
        first, close_first = client._get_client()
        second, close_second = client._get_client()
        assert first is second is client._shared_client
        assert close_first is False
        assert close_second is False
        shared = client._shared_client
        client.close()
        assert shared.is_closed is True
        assert client._shared_client is None
    finally:
        client.close()


def test_shared_services_uses_real_halal_http_client(monkeypatch):
    class DummyClassifier:
        def __init__(self, *args, **kwargs):
            pass

    monkeypatch.setattr(checks_service, "IngredientClassifier", DummyClassifier)
    monkeypatch.setattr(checks_service, "IntentClassifier", DummyClassifier)
    previous = checks_service._SHARED
    checks_service._SHARED = None
    try:
        shared = checks_service._shared_services()
        assert isinstance(shared["halal_http"], httpx.Client)
        assert shared["halal_http"].is_closed is False
        agent = checks_service._agent()
        assert agent.halal._client is shared["halal_http"]
        assert agent._owns_halal is False
        halal_http = shared["halal_http"]
    finally:
        checks_service.close_shared_services()
        checks_service._SHARED = previous
    assert halal_http.is_closed is True


def test_halal_blocks_cross_origin_redirect_and_keeps_api_key_local(
    isolated_http_cache,
):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "api.test":
            return httpx.Response(302, headers={"location": "https://evil.test/steal"})
        raise AssertionError("cross-origin redirect must not be followed")

    client = halal_mod.HalalClient(
        base_url="https://api.test",
        api_key="secret-key",
        retries=0,
        transport=httpx.MockTransport(handler),
    )
    try:
        result = client.search("wardah")
    finally:
        client.close()

    assert len(seen) == 1
    assert str(seen[0].url).startswith("https://api.test/")
    assert seen[0].headers.get("x-api-key") == "secret-key"
    assert result[0].status == "unknown"
    assert "blocked cross-origin redirect" in (result[0].note or "")


def test_halal_follows_same_origin_redirect_with_api_key(isolated_http_cache):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-api-key") == "secret-key"
        seen.append(str(request.url))
        if request.url.path == "/v1/halal/search":
            return httpx.Response(
                307,
                headers={"location": "/v2/halal/search?q=wardah&limit=5"},
            )
        assert request.url.path == "/v2/halal/search"
        return httpx.Response(200, json={"data": []})

    client = halal_mod.HalalClient(
        base_url="https://api.test",
        api_key="secret-key",
        retries=0,
        transport=httpx.MockTransport(handler),
    )
    try:
        result = client.search("wardah")
    finally:
        client.close()

    assert len(seen) == 2
    assert "q=wardah" in seen[1]
    assert result[0].status == "not_found"


def test_halal_retries_invalid_json_with_backoff(isolated_http_cache, monkeypatch):
    calls: list[httpx.Request] = []
    sleeps: list[float] = []
    monkeypatch.setattr(halal_mod.time, "sleep", lambda seconds: sleeps.append(seconds))

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200,
                text="<html>oops</html>",
                headers={"content-type": "text/html"},
            )
        return httpx.Response(200, json={"data": []})

    client = halal_mod.HalalClient(
        base_url="https://api.test",
        api_key="test-key",
        retries=1,
        transport=httpx.MockTransport(handler),
    )
    try:
        result = client.search("wardah")
    finally:
        client.close()

    assert len(calls) == 2
    assert sleeps == [0.4]
    assert result[0].status == "not_found"


def test_halal_invalid_json_error_is_not_cached(isolated_http_cache):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, text="not-json", headers={"content-type": "text/plain"})

    client = halal_mod.HalalClient(
        base_url="https://api.test",
        api_key="test-key",
        retries=0,
        transport=httpx.MockTransport(handler),
    )
    try:
        first = client.search("wardah")
        second = client.search("wardah")
    finally:
        client.close()

    assert len(calls) == 2
    assert first[0].status == "unknown"
    assert "Invalid JSON response" in (first[0].note or "")
    assert second[0].status == "unknown"


def test_maybe_cleanup_ocr_does_not_advance_marker_on_failure(monkeypatch):
    monkeypatch.setattr(ocr_storage, "_LAST_CLEANUP", _CLEANUP_SENTINEL)
    calls: list[str] = []

    def fail(_db):
        calls.append("fail")
        raise RuntimeError("disk error")

    monkeypatch.setattr(ocr_storage, "cleanup_ocr_files", fail)
    ocr_storage.maybe_cleanup_ocr_files(object())
    assert ocr_storage._LAST_CLEANUP == _CLEANUP_SENTINEL
    assert calls == ["fail"]

    def succeed(_db):
        calls.append("ok")

    monkeypatch.setattr(ocr_storage, "cleanup_ocr_files", succeed)
    ocr_storage.maybe_cleanup_ocr_files(object())
    assert ocr_storage._LAST_CLEANUP > _CLEANUP_SENTINEL
    assert calls == ["fail", "ok"]

    ocr_storage.maybe_cleanup_ocr_files(object())
    assert calls == ["fail", "ok"]


def test_cleanup_old_buckets_does_not_advance_marker_on_failure(monkeypatch):
    monkeypatch.setattr(rate_limit, "_LAST_CLEANUP", _CLEANUP_SENTINEL)

    class FlakyDb:
        def __init__(self):
            self.fail = True
            self.executes = 0
            self.commits = 0
            self.rollbacks = 0

        def execute(self, _statement):
            self.executes += 1
            if self.fail:
                raise RuntimeError("db down")

        def commit(self):
            self.commits += 1

        def rollback(self):
            self.rollbacks += 1

    db = FlakyDb()
    rate_limit.cleanup_old_buckets(db)
    assert rate_limit._LAST_CLEANUP == _CLEANUP_SENTINEL
    assert db.rollbacks == 1
    assert db.commits == 0

    db.fail = False
    rate_limit.cleanup_old_buckets(db)
    assert rate_limit._LAST_CLEANUP > _CLEANUP_SENTINEL
    assert db.commits == 1
    assert db.executes == 2

    rate_limit.cleanup_old_buckets(db)
    assert db.executes == 2


def _make_request(peer: str = "10.0.0.1", forwarded: str | None = None) -> Request:
    headers = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode("latin-1")))
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": headers,
            "client": (peer, 12345),
            "server": ("testserver", 80),
            "scheme": "http",
            "query_string": b"",
            "root_path": "",
            "http_version": "1.1",
        }
    )


def test_resolve_client_ip_trusted_proxy_hops():
    assert resolve_client_ip(_make_request(forwarded="1.1.1.1"), trusted_proxy_hops=0) == "10.0.0.1"
    assert (
        resolve_client_ip(
            _make_request(forwarded="1.1.1.1, 203.0.113.9"), trusted_proxy_hops=1
        )
        == "203.0.113.9"
    )
    assert (
        resolve_client_ip(
            _make_request(forwarded="1.1.1.1, 203.0.113.9"), trusted_proxy_hops=2
        )
        == "1.1.1.1"
    )
    assert resolve_client_ip(_make_request(forwarded="1.1.1.1"), trusted_proxy_hops=2) == "10.0.0.1"
    assert resolve_client_ip(_make_request(forwarded=""), trusted_proxy_hops=1) == "10.0.0.1"


def test_enforce_api_limits_ip_bucket_blocks_new_guest_subjects():
    monkeypatch_env = {
        "RATE_LIMIT_GENERAL_PER_MINUTE": "100",
        "RATE_LIMIT_RUN_PER_MINUTE": "10",
        "RATE_LIMIT_RUN_PER_HOUR": "100",
        "RATE_LIMIT_RUN_PER_DAY": "100",
        "RATE_LIMIT_RUN_GLOBAL_PER_MINUTE": "100",
        "RATE_LIMIT_RUN_IP_PER_MINUTE": "1",
        "RATE_LIMIT_RUN_IP_PER_HOUR": "100",
        "RATE_LIMIT_RUN_IP_PER_DAY": "100",
    }
    previous = {key: os.environ.get(key) for key in monkeypatch_env}
    os.environ.update(monkeypatch_env)
    get_settings.cache_clear()
    try:
        SessionLocal = _memory_session_factory()
        with SessionLocal() as db:
            enforce_api_limits(db, subject="user:guest-a", scope="run", client_ip="203.0.113.5")
            with pytest.raises(HTTPException) as exc:
                enforce_api_limits(
                    db, subject="user:guest-b", scope="run", client_ip="203.0.113.5"
                )
            assert exc.value.status_code == 429
            assert "run_ip_per_minute" in exc.value.detail
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        get_settings.cache_clear()


class _FakeAgent:
    def __init__(self, *args, **kwargs):
        pass

    def evaluate(self, query, user_data=None, selected_barcode=None, **kwargs):
        return AgentReport(
            query=query,
            intents=["check_halal"],
            entities={},
            verdict={"overall_risk": "unknown"},
        )

    def close(self):
        return None


def _make_api_client(monkeypatch, tmp_path, *, user: AuthUser) -> TestClient:
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setenv("AGENT_LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("AUTH_REQUIRED", "true")

    def _get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def _set_ip_limits(monkeypatch, *, ip_minute: str, trusted_hops: str = "0"):
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MINUTE", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_MINUTE", "10")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_HOUR", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_PER_DAY", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_GLOBAL_PER_MINUTE", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_IP_PER_MINUTE", ip_minute)
    monkeypatch.setenv("RATE_LIMIT_RUN_IP_PER_HOUR", "100")
    monkeypatch.setenv("RATE_LIMIT_RUN_IP_PER_DAY", "100")
    monkeypatch.setenv("RATE_LIMIT_TRUSTED_PROXY_HOPS", trusted_hops)


def test_api_rate_limit_blocks_new_guest_from_same_ip(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.checks.SkincareAgent", _FakeAgent)
    _set_ip_limits(monkeypatch, ip_minute="1")
    client = _make_api_client(monkeypatch, tmp_path, user=AuthUser(uid="guest-a", claims={}))

    first = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert first.status_code == 200

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="guest-b", claims={})
    second = client.post("/api/v1/checks", json={"query": "cek wardah"})
    assert second.status_code == 429
    assert "run_ip_per_minute" in second.json()["detail"]


def test_api_rate_limit_uses_trusted_forwarded_ip(monkeypatch, tmp_path):
    monkeypatch.setattr("app.services.checks.SkincareAgent", _FakeAgent)
    _set_ip_limits(monkeypatch, ip_minute="1", trusted_hops="1")
    client = _make_api_client(monkeypatch, tmp_path, user=AuthUser(uid="guest-a", claims={}))

    first = client.post(
        "/api/v1/checks",
        json={"query": "cek wardah"},
        headers={"X-Forwarded-For": "203.0.113.10"},
    )
    assert first.status_code == 200

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="guest-b", claims={})
    second = client.post(
        "/api/v1/checks",
        json={"query": "cek wardah"},
        headers={"X-Forwarded-For": "203.0.113.20"},
    )
    assert second.status_code == 200

    client.app.dependency_overrides[get_current_user] = lambda: AuthUser(uid="guest-c", claims={})
    third = client.post(
        "/api/v1/checks",
        json={"query": "cek wardah"},
        headers={"X-Forwarded-For": "198.51.100.77, 203.0.113.20"},
    )
    assert third.status_code == 429
    assert "run_ip_per_minute" in third.json()["detail"]


def test_ocr_scan_claim_is_atomic_against_stale_scan(monkeypatch):
    SessionLocal = _memory_session_factory()
    with SessionLocal() as db:
        scan = OcrScan(
            user_id="u1",
            storage_path="unused.jpg",
            media_type="image/jpeg",
            sha256="a" * 64,
            ocr_text="label",
            extracted={},
            corrections={},
        )
        db.add(scan)
        db.commit()
        scan_id = scan.id
        first = checks_service._start_check(
            db, query="first", user_id="u1", user_data=None, scan=scan
        )
        first_id = first.id

    stale_scan = SimpleNamespace(id=scan_id)
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as exc:
            checks_service._start_check(
                db, query="second", user_id="u1", user_data=None, scan=stale_scan
            )
        assert exc.value.status_code == 409
        assert exc.value.detail == "OCR scan already linked to a check"

    with SessionLocal() as db:
        checks = db.scalars(select(Check)).all()
        assert [check.id for check in checks] == [first_id]
        linked = db.get(OcrScan, scan_id)
        assert linked is not None
        assert linked.check_id == first_id


def test_chat_turns_for_same_session_are_serialized(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite+pysqlite:///{(tmp_path / 'chat.db').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session_id = uuid.uuid4()
    with SessionLocal() as db:
        db.add(ChatSession(id=session_id, user_id="u1", title="chat"))
        db.commit()

    first_entered = threading.Event()
    release_first = threading.Event()
    contexts: list[Product | None] = []
    contexts_lock = threading.Lock()

    class SerializedAgent:
        def evaluate(
            self,
            *,
            query,
            user_data=None,
            context_product=None,
            context_check_id=None,
            pending_compare=False,
            **_kwargs,
        ):
            with contexts_lock:
                index = len(contexts)
                contexts.append(context_product)
            if index == 0:
                first_entered.set()
                assert release_first.wait(5)
            entities = (
                {"product_identity_source": "conversation_context"}
                if context_product is not None
                else {}
            )
            product = context_product or Product(
                barcode="111", name="Wardah UV Shield", brand="Wardah"
            )
            return AgentReport(
                query=query,
                intents=["check_halal"],
                entities=entities,
                product=product,
                verdict={"overall_risk": "low"},
            )

        def close(self):
            return None

    monkeypatch.setattr(checks_service, "_agent", lambda: SerializedAgent())

    results: dict[str, dict] = {}

    def run_turn(name: str, query: str):
        db = SessionLocal()
        try:
            check = chats_service.create_turn(
                db,
                session_id=session_id,
                user_id="u1",
                query=query,
            )
            results[name] = {"id": check.id, "status": check.status}
        finally:
            db.close()

    first_thread = threading.Thread(
        target=run_turn, args=("first", "Cek halal Wardah UV Shield"), daemon=True
    )
    second_thread = threading.Thread(
        target=run_turn, args=("second", "halal nggak?"), daemon=True
    )
    first_thread.start()
    assert first_entered.wait(5)
    second_thread.start()
    time.sleep(0.2)
    assert len(contexts) == 1
    release_first.set()
    first_thread.join(10)
    second_thread.join(10)

    assert not first_thread.is_alive()
    assert not second_thread.is_alive()
    assert len(contexts) == 2
    assert contexts[0] is None
    assert contexts[1] is not None
    assert contexts[1].name == "Wardah UV Shield"
    assert results["first"]["status"] == "completed"
    assert results["second"]["status"] == "completed"
    with SessionLocal() as db:
        turns = db.scalars(select(Check).where(Check.session_id == session_id)).all()
        assert len(turns) == 2
        first_check = db.get(Check, results["first"]["id"])
        second_check = db.get(Check, results["second"]["id"])
        assert first_check is not None and first_check.status == "completed"
        assert second_check is not None and second_check.status == "completed"
        assert second_check.context_check_id == first_check.id


def test_stale_running_checks_are_reaped_and_fresh_checks_are_not(monkeypatch):
    monkeypatch.setenv("CHECK_RUNNING_TIMEOUT_S", "600")
    SessionLocal = _memory_session_factory()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        session = ChatSession(
            user_id="u1",
            title="stale",
            updated_at=now - timedelta(seconds=900),
        )
        db.add(session)
        db.flush()
        stale = Check(
            user_id="u1",
            session_id=session.id,
            status="running",
            query="stale",
            intents=[],
            entities={},
            user_data={},
            missing_data=[],
            updated_at=now - timedelta(seconds=700),
        )
        fresh = Check(
            user_id="u1",
            status="running",
            query="fresh",
            intents=[],
            entities={},
            user_data={},
            missing_data=[],
            updated_at=now - timedelta(seconds=10),
        )
        completed = Check(
            user_id="u1",
            status="completed",
            query="done",
            intents=[],
            entities={},
            user_data={},
            missing_data=[],
            updated_at=now - timedelta(days=2),
        )
        db.add_all([stale, fresh, completed])
        db.commit()
        stale_id, fresh_id, completed_id, session_id = (
            stale.id,
            fresh.id,
            completed.id,
            session.id,
        )

    with SessionLocal() as db:
        assert checks_service.reap_stale_checks(db, now=now) == 1
        stale_db = db.get(Check, stale_id)
        fresh_db = db.get(Check, fresh_id)
        completed_db = db.get(Check, completed_id)
        assert stale_db is not None and stale_db.status == "failed"
        assert stale_db.error == "Check evaluation timed out"
        assert abs(stale_db.updated_at.replace(tzinfo=timezone.utc).timestamp() - now.timestamp()) < 1
        assert fresh_db is not None and fresh_db.status == "running"
        assert completed_db is not None and completed_db.status == "completed"
        events = checks_service.list_events(db, stale_id)
        assert [event.event_type for event in events] == ["check_failed"]
        assert events[0].payload == {
            "error": "Check evaluation timed out",
            "reason": "stale",
        }
        assert checks_service.list_events(db, fresh_id) == []
        stored_session = db.get(ChatSession, session_id)
        assert stored_session is not None
        assert (
            stored_session.updated_at.replace(tzinfo=timezone.utc)
            > now - timedelta(seconds=900)
        )
        assert checks_service.reap_stale_checks(db, now=now) == 0
        assert len(checks_service.list_events(db, stale_id)) == 1


def test_get_check_and_list_checks_do_not_reap_stale_running_checks(monkeypatch):
    monkeypatch.setenv("CHECK_RUNNING_TIMEOUT_S", "600")
    SessionLocal = _memory_session_factory()
    now = datetime.now(timezone.utc)

    def create_stale(query: str) -> uuid.UUID:
        with SessionLocal() as db:
            check = Check(
                user_id="u1",
                status="running",
                query=query,
                intents=[],
                entities={},
                user_data={},
                missing_data=[],
                updated_at=now - timedelta(seconds=700),
            )
            db.add(check)
            db.commit()
            return check.id

    get_id = create_stale("via-get")
    with SessionLocal() as db:
        check = checks_service.get_check(db, get_id, user_id="u1")
        assert check.status == "running"

    list_id = create_stale("via-list")
    with SessionLocal() as db:
        items, _has_more = checks_service.list_checks(db, user_id="u1", limit=10, offset=0)
        items_by_id = {item.id: item for item in items}
        assert set(items_by_id) == {get_id, list_id}
        assert items_by_id[get_id].status == "running"
        assert items_by_id[list_id].status == "running"
        assert checks_service.list_events(db, get_id) == []


async def _inline_to_thread(func, *args):
    return func(*args)


def test_check_reaper_runs_only_while_db_is_recently_active(monkeypatch):
    calls: list[float] = []
    monkeypatch.setattr(check_reaper, "reap_once", lambda: calls.append(time.monotonic()) or 0)
    monkeypatch.setattr(check_reaper.asyncio, "to_thread", _inline_to_thread)
    monkeypatch.setattr(db_session, "_last_activity", None)

    async def scenario() -> None:
        task = asyncio.create_task(check_reaper.run_check_reaper(0.01))
        try:
            await asyncio.sleep(0.05)
            assert calls == []
            db_session.mark_db_activity()
            await asyncio.sleep(0.05)
            assert len(calls) >= 1
            monkeypatch.setattr(db_session, "_last_activity", time.monotonic() - 1000)
            await asyncio.sleep(0.02)
            before = len(calls)
            await asyncio.sleep(0.05)
            assert len(calls) == before
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(scenario())


def test_check_reaper_survives_failures(monkeypatch):
    attempts: list[int] = []

    def flaky() -> int:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("db down")
        return 0

    monkeypatch.setattr(check_reaper, "reap_once", flaky)
    monkeypatch.setattr(check_reaper.asyncio, "to_thread", _inline_to_thread)
    monkeypatch.setattr(db_session, "_last_activity", None)

    async def scenario() -> None:
        db_session.mark_db_activity()
        task = asyncio.create_task(check_reaper.run_check_reaper(0.01))
        try:
            await asyncio.sleep(0.06)
            assert len(attempts) >= 2
            assert not task.done()
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(scenario())
