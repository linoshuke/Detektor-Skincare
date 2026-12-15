"""Offline tests for the real HTTP clients' failure paths.

`httpx.MockTransport` injects 401/timeout/404/5xx without touching the network.
The cache DB is redirected to a temp file so tests do not read stale responses.
"""

from __future__ import annotations

import httpx
import pytest

import agent.cache as cache_mod
from agent.tools.halal import HalalClient
from agent.tools.obf import OBFClient


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_mod, "CACHE_DB", tmp_path / "http_cache.db")


def _client(handler, **kwargs) -> HalalClient:
    return HalalClient(
        base_url="https://api.test",
        api_key="test-key",
        retries=0,
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


def test_halal_401_is_unknown_not_verified():
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized"})

    res = _client(handler).search("wardah")
    assert len(res) == 1
    assert res[0].status == "unknown"
    assert "401" in (res[0].note or "")
    assert res[0].status != "verified"


def test_halal_timeout_is_unknown():
    def handler(request):
        raise httpx.ReadTimeout("simulated timeout", request=request)

    res = _client(handler).search("wardah")
    assert res[0].status == "unknown"
    assert "Timeout" in (res[0].note or "") or "timeout" in (res[0].note or "")


def test_halal_500_is_unknown():
    def handler(request):
        return httpx.Response(500, json={"error": "server"})

    res = _client(handler).search("wardah")
    assert res[0].status == "unknown"


def test_halal_empty_is_not_found():
    def handler(request):
        return httpx.Response(200, json={"data": []})

    res = _client(handler).search("wardah")
    assert res[0].status == "not_found"


def test_halal_record_without_url_is_needs_review():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "product_name": "Wardah UV Shield",
                        "brand": "Wardah",
                        "certificate_no": "IDM0001",
                    }
                ]
            },
        )

    res = _client(handler).search("wardah")
    assert res[0].status == "needs_review"
    assert res[0].certificate_no == "IDM0001"
    assert res[0].evidence_url is None
    assert res[0].evidence is not None
    assert res[0].evidence.status == "needs_review"
    assert res[0].evidence.url is None
    assert res[0].evidence.url_kind == "api_endpoint"


def test_halal_record_with_invalid_url_is_needs_review():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "product_name": "Wardah UV Shield",
                        "brand": "Wardah",
                        "certificate_no": "IDM0001",
                        "url": "not-a-url",
                    }
                ]
            },
        )

    res = _client(handler).search("wardah")
    assert res[0].status == "needs_review"
    assert res[0].evidence_url is None
    assert res[0].evidence is not None
    assert res[0].evidence.status == "needs_review"
    assert res[0].evidence.url is None
    assert res[0].evidence.url_kind == "api_endpoint"


def test_halal_record_with_url_is_verified():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "product_name": "Wardah UV Shield",
                        "brand": "Wardah",
                        "certificate_no": "IDM0001",
                        "url": "https://halal.example/IDM0001",
                    }
                ]
            },
        )

    res = _client(handler).search("wardah")
    assert res[0].status == "verified"
    assert res[0].evidence_url == "https://halal.example/IDM0001"


def test_halal_without_key_skips_request():
    calls: list[httpx.Request] = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"data": []})

    client = HalalClient(
        base_url="https://api.test",
        api_key=None,
        retries=0,
        transport=httpx.MockTransport(handler),
    )
    res = client.search("wardah")
    assert res[0].status == "unknown"
    assert "belum diisi" in (res[0].note or "")
    assert calls == []


def test_bpom_401_is_unknown():
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized"})

    items = _client(handler).search_bpom("wardah")
    assert items[0]["status"] == "unknown"
    assert "401" in items[0]["note"]


def test_obf_timeout_returns_empty_and_records_error():
    def handler(request):
        raise httpx.ReadTimeout("simulated timeout", request=request)

    client = OBFClient(
        base_url="https://obf.test", retries=0, transport=httpx.MockTransport(handler)
    )
    assert client.search("wardah") == []
    assert client.last_error and "Timeout" in client.last_error


def test_obf_404_returns_empty_and_records_error():
    def handler(request):
        return httpx.Response(404)

    client = OBFClient(
        base_url="https://obf.test", retries=0, transport=httpx.MockTransport(handler)
    )
    assert client.search("wardah") == []
    assert client.last_error and "404" in client.last_error


def test_obf_retries_once_then_succeeds(monkeypatch):
    monkeypatch.setattr("agent.tools.obf.time.sleep", lambda _s: None)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"products": [{"product_name": "Wardah"}]})

    client = OBFClient(
        base_url="https://obf.test", retries=1, transport=httpx.MockTransport(handler)
    )
    products = client.search("wardah")
    assert [p.name for p in products] == ["Wardah"]
    assert client.last_error is None
    assert calls["n"] == 2


def test_obf_malformed_json_records_error():
    def handler(request):
        return httpx.Response(200, text="not json")

    client = OBFClient(
        base_url="https://obf.test", retries=0, transport=httpx.MockTransport(handler)
    )
    assert client.search("wardah") == []
    assert client.last_error
