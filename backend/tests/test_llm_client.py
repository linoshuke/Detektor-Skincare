from __future__ import annotations

import json

import httpx

from agent.llm.client import GeminiClient
from agent.llm.config import GeminiConfig, fingerprint_key
from agent.llm.quota import QuotaStore


def _cfg(tmp_path, **overrides):
    base = dict(
        enabled=True,
        api_key="test-key",
        model="gemini-3.5-flash-lite",
        base_url="https://gemini.test/v1beta",
        rpm=10,
        tpm=100000,
        rpd=100,
        tpd=1000000,
        max_output_tokens=64,
        temperature=0.0,
        timeout_s=5.0,
        max_retries=0,
        usage_db=str(tmp_path / "usage.db"),
    )
    base.update(overrides)
    return GeminiConfig(**base)


def test_generate_success_records_usage(tmp_path):
    def handler(request: httpx.Request):
        assert request.headers.get("x-goog-api-key") == "test-key"
        assert request.url.path.endswith("/models/gemini-3.5-flash-lite:generateContent")
        body = json.loads(request.content.decode("utf-8"))
        assert body["contents"][0]["parts"][0]["text"] == "hello"
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "OK"}]}}],
                "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1, "totalTokenCount": 4},
            },
        )

    client = GeminiClient(config=_cfg(tmp_path), transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is True
    assert res.text == "OK"
    assert res.total_tokens == 4
    snap = QuotaStore(tmp_path / "usage.db").snapshot(rpm=10, tpm=100000, rpd=100, tpd=1000000)
    assert snap.day_requests == 1
    assert snap.day_tokens == 4


def test_disabled_does_not_call_network(tmp_path):
    called = {"n": 0}

    def handler(request: httpx.Request):
        called["n"] += 1
        return httpx.Response(200, json={})

    client = GeminiClient(config=_cfg(tmp_path, enabled=False), transport=httpx.MockTransport(handler))
    res = client.ping()
    assert res.ok is False
    assert res.status == "disabled"
    assert called["n"] == 0


def test_missing_key_does_not_call_network(tmp_path):
    called = {"n": 0}

    def handler(request: httpx.Request):
        called["n"] += 1
        return httpx.Response(200, json={})

    client = GeminiClient(config=_cfg(tmp_path, api_key=""), transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "no_key"
    assert called["n"] == 0


def test_unauthorized_returns_safe_error(tmp_path):
    secret = "top-secret-key"

    def handler(request: httpx.Request):
        return httpx.Response(401, json={"error": {"status": "UNAUTHENTICATED", "message": "API key invalid"}})

    client = GeminiClient(config=_cfg(tmp_path, api_key=secret), transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "unauthorized"
    assert secret not in (res.error or "")
    assert "invalid" in (res.error or "").lower()


def test_rate_limited_parses_retry_after(tmp_path):
    def handler(request: httpx.Request):
        return httpx.Response(
            429,
            headers={"retry-after": "7"},
            json={
                "error": {
                    "status": "RESOURCE_EXHAUSTED",
                    "message": "Quota exceeded",
                    "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7s"}],
                }
            },
        )

    client = GeminiClient(config=_cfg(tmp_path), transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "rate_limited"
    assert res.retry_after_s == 7


def test_malformed_json_is_handled(tmp_path):
    def handler(request: httpx.Request):
        return httpx.Response(200, content=b"not-json")

    client = GeminiClient(config=_cfg(tmp_path), transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "malformed_response"


def _ok_response():
    return httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": "OK"}]}}],
            "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1, "totalTokenCount": 4},
        },
    )


def test_rate_limited_key_rotates_to_next_and_stays_cooling(tmp_path):
    seen: list[str] = []

    def handler(request: httpx.Request):
        key = request.headers.get("x-goog-api-key")
        seen.append(key)
        if key == "key-one":
            return httpx.Response(429, headers={"retry-after": "30"}, json={"error": {"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded"}})
        return _ok_response()

    cfg = _cfg(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler))

    first = client.generate("hello")
    assert first.ok is True
    assert first.key_id == fingerprint_key("key-two")
    assert seen == ["key-one", "key-two"]

    second = client.generate("hello")
    assert second.ok is True
    assert second.key_id == fingerprint_key("key-two")
    assert seen == ["key-one", "key-two", "key-two"]


def test_exhausted_local_quota_key_is_skipped(tmp_path):
    seen: list[str] = []

    def handler(request: httpx.Request):
        seen.append(request.headers.get("x-goog-api-key"))
        return _ok_response()

    cfg = _cfg(tmp_path, rpd=1, api_keys=("key-one", "key-two"))
    store = QuotaStore(cfg.usage_db)
    store.record(model=cfg.model, kind="generate", status="ok", total_tokens=10, key_id=fingerprint_key("key-one"))
    client = GeminiClient(config=cfg, quota=store, transport=httpx.MockTransport(handler))

    res = client.generate("hello")
    assert res.ok is True
    assert seen == ["key-two"]


def test_unauthorized_key_rotates_to_next(tmp_path):
    seen: list[str] = []

    def handler(request: httpx.Request):
        key = request.headers.get("x-goog-api-key")
        seen.append(key)
        if key == "key-one":
            return httpx.Response(401, json={"error": {"status": "UNAUTHENTICATED", "message": "API key invalid"}})
        return _ok_response()

    cfg = _cfg(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler))

    res = client.generate("hello")
    assert res.ok is True
    assert seen == ["key-one", "key-two"]
    assert res.key_id == fingerprint_key("key-two")


def test_all_keys_rate_limited_returns_earliest_retry_and_skips_next_call(tmp_path):
    calls = {"n": 0}

    def handler(request: httpx.Request):
        calls["n"] += 1
        return httpx.Response(429, headers={"retry-after": "5"}, json={"error": {"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded"}})

    cfg = _cfg(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler))

    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "rate_limited"
    assert res.retry_after_s == 5
    assert calls["n"] == 2

    blocked = client.generate("hello")
    assert blocked.ok is False
    assert blocked.status == "rate_limited"
    assert blocked.error == "cooldown"
    assert calls["n"] == 2


def test_server_error_and_timeout_rotate_to_next_key(tmp_path):
    import httpx as _httpx

    for kind in ("timeout", "server_error"):
        seen: list[str] = []

        def handler(request: _httpx.Request, kind=kind):
            key = request.headers.get("x-goog-api-key")
            seen.append(key)
            if key == "key-one":
                if kind == "timeout":
                    raise _httpx.ReadTimeout("slow")
                return _httpx.Response(500, json={"error": {"status": "INTERNAL", "message": "boom"}})
            return _ok_response()

        cfg = _cfg(tmp_path / kind, api_keys=("key-one", "key-two"))
        client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler))
        res = client.generate("hello")
        assert res.ok is True, kind
        assert res.key_id == fingerprint_key("key-two"), kind
        assert seen == ["key-one", "key-two"], kind


def test_all_keys_timeout_reports_last_error(tmp_path):
    def handler(request):
        raise httpx.ReadTimeout("slow")

    cfg = _cfg(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "timeout"
    assert res.key_id == fingerprint_key("key-two")


def test_list_models_rotates_on_timeout_and_server_error(tmp_path):
    seen: list[str] = []

    def handler_timeout(request):
        key = request.headers.get("x-goog-api-key")
        seen.append(key)
        if key == "key-one":
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, json={"models": [{"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]}]})

    cfg = _cfg(tmp_path, api_keys=("key-one", "key-two"))
    client = GeminiClient(config=cfg, transport=httpx.MockTransport(handler_timeout))
    res = client.list_models()
    assert res.ok is True
    assert res.raw["count"] == 1
    assert seen == ["key-one", "key-two"]

    seen.clear()

    def handler_all_fail(request):
        seen.append(request.headers.get("x-goog-api-key"))
        return httpx.Response(503, json={"error": {"status": "UNAVAILABLE", "message": "down"}})

    client2 = GeminiClient(config=cfg, transport=httpx.MockTransport(handler_all_fail))
    res2 = client2.list_models()
    assert res2.ok is False
    assert res2.status == "server_error"
    assert seen == ["key-one", "key-two"]


def test_quota_block_prevents_call(tmp_path):
    called = {"n": 0}

    def handler(request: httpx.Request):
        called["n"] += 1
        return httpx.Response(200, json={})

    cfg = _cfg(tmp_path, rpd=1)
    store = QuotaStore(cfg.usage_db)
    store.record(model=cfg.model, kind="generate", status="ok", total_tokens=10)
    client = GeminiClient(config=cfg, quota=store, transport=httpx.MockTransport(handler))
    res = client.generate("hello")
    assert res.ok is False
    assert res.status == "quota_blocked"
    assert res.error == "rpd_exceeded"
    assert called["n"] == 0
