"""Offline tests for the real HTTP clients' failure paths.

`httpx.MockTransport` injects 401/timeout/404/5xx without touching the network.
The cache DB is redirected to a temp file so tests do not read stale responses.
"""

from __future__ import annotations

import httpx
import pytest

import agent.cache as cache_mod
from agent.assessments import _bpom_review, _halal_status
from agent.schemas import Product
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


def test_halal_record_without_url_builds_public_bpjph_url():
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
    assert res[0].status == "verified"
    assert res[0].certificate_no == "IDM0001"
    assert res[0].evidence_url == "https://bpjph.halal.go.id/cari/sertifikat?no_regis=IDM0001"
    assert res[0].evidence is not None
    assert res[0].evidence.status == "verified"
    assert res[0].evidence.url == res[0].evidence_url
    assert res[0].evidence.url_kind == "public_record"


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
        api_key="",
        retries=0,
        transport=httpx.MockTransport(handler),
    )
    res = client.search("wardah")
    assert res[0].status == "unknown"
    assert "belum diisi" in (res[0].note or "")
    assert calls == []


def test_halal_ahmadsanusi_shape_builds_public_url():
    def handler(request):
        assert request.headers.get("X-API-Key") == "test-key"
        return httpx.Response(
            200,
            json={
                "status": "success",
                "meta": {"source": "bpjph", "cache_hit": False},
                "data": [
                    {
                        "nomor_sertifikat": "ID00410012292710923",
                        "nama_produk": "Wardah Staylock Lip Matte 16 Prune",
                        "nama_produsen": "A&H INTERNATIONAL COSMETICS CO., LTD.",
                        "tgl_terbit": "2026-09-05",
                        "status": "AKTIF",
                        "source_provider": "bpjph",
                    }
                ],
            },
        )

    res = _client(handler).search("wardah")
    assert res[0].status == "verified"
    assert res[0].certificate_no == "ID00410012292710923"
    assert res[0].brand == "A&H INTERNATIONAL COSMETICS CO., LTD."
    assert res[0].evidence_url == (
        "https://bpjph.halal.go.id/cari/sertifikat?no_regis=ID00410012292710923"
    )


def test_bpom_ahmadsanusi_shape_normalizes_fields():
    def handler(request):
        assert request.headers.get("X-API-Key") == "test-key"
        return httpx.Response(
            200,
            json={
                "status": "success",
                "meta": {"source": "cekbpom.pom.go.id"},
                "data": [
                    {
                        "nomor_registrasi": "NA18260301358",
                        "nama_produk": "W Skin Mimic Foundation Tint 11C Pink Fair",
                        "merek": "WARDAH",
                        "nama_produsen": "PARAGON TECHNOLOGY AND INNOVATION, PT",
                        "kategori": "Kosmetika",
                        "tgl_terbit": "2026-11-03",
                        "tgl_kadaluwarsa": "2029-11-02",
                        "status": "Berlaku",
                    }
                ],
            },
        )

    items = _client(handler).search_bpom("wardah")
    assert items[0]["notification_no"] == "NA18260301358"
    assert items[0]["nama_produk"] == "W Skin Mimic Foundation Tint 11C Pink Fair"
    assert items[0]["merk"] == "WARDAH"
    assert items[0]["pendaftar"] == "PARAGON TECHNOLOGY AND INNOVATION, PT"
    assert items[0]["valid_until"] == "2029-11-02"
    assert items[0]["url"] == "https://cekbpom.pom.go.id/all-produk?keyword=NA18260301358"


def test_bpom_401_is_unknown():
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized"})

    items = _client(handler).search_bpom("wardah")
    assert items[0]["status"] == "unknown"
    assert "401" in items[0]["note"]


def test_expired_halal_and_bpom_records_need_review():
    product = Product(name="Wardah UV Shield", brand="Wardah")
    status, note, url = _halal_status(
        "verified",
        None,
        "https://halal.example/IDM0001",
        "product",
        product,
        "2000-01-01",
    )
    assert status == "cert_expired"
    assert note and "sudah lewat" in note
    assert url == "https://halal.example/IDM0001"

    bpom_status, bpom_note = _bpom_review(
        "NA123456789",
        "https://bpom.example/NA123456789",
        product,
        "product",
        "2000-01-01",
    )
    assert bpom_status == "needs_review"
    assert bpom_note and "sudah lewat" in bpom_note


def test_future_or_unparseable_valid_until_does_not_downgrade_verified_record():
    product = Product(name="Wardah UV Shield", brand="Wardah")
    for valid_until in ("2099-12-31", "unparseable"):
        status, _note, _url = _halal_status(
            "verified",
            None,
            "https://halal.example/IDM0001",
            "product",
            product,
            valid_until,
        )
        assert status == "verified"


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
