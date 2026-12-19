from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from agent.cache import cache_get, cache_key, cache_set
from agent.schemas import Evidence, HalalResult
from agent.settings import HALAL_API_BASE, HALAL_API_KEY, HALAL_TIMEOUT_S, HTTP_RETRIES, REQUEST_BUDGET_S


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def is_public_url(url: str | None) -> bool:
    """True only for an absolute http(s) URL with a host.

    A certificate number without a resolvable public record URL is not
    verifiable, so empty/relative/placeholder strings must not count.
    """
    if not isinstance(url, str):
        return False
    candidate = url.strip()
    if not candidate:
        return False
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


class HalalClient:
    """Client for the public halal/BPOM API.

    The API may be unavailable or unauthenticated. Every failure is converted
    into an explicit ``unknown``/``needs_review`` result instead of crashing the
    agent or silently pretending that a product is verified.
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
        retries: int | None = None,
        transport: httpx.BaseTransport | None = None,
        client: httpx.Client | None = None,
        request_budget_s: float | None = None,
    ):
        self.base_url = (base_url or HALAL_API_BASE or "https://api.ahmadsanusi.com").rstrip("/")
        self.api_key = api_key if api_key is not None else HALAL_API_KEY
        self.timeout = HALAL_TIMEOUT_S if timeout is None else timeout
        self.retries = HTTP_RETRIES if retries is None else retries
        self.request_budget_s = REQUEST_BUDGET_S if request_budget_s is None else request_budget_s
        # Injectable transport keeps the failure paths (401/timeout/5xx)
        # testable offline with httpx.MockTransport.
        self.transport = transport
        self._client = client
        # Eager init avoids a lazy-init race when assessment steps run in parallel.
        self._shared_client: httpx.Client | None = (
            None
            if client is not None or transport is not None
            else httpx.Client(timeout=self.timeout, headers=self._headers())
        )

    def _get_client(self) -> tuple[httpx.Client, bool]:
        if self._client is not None:
            return self._client, False
        if self.transport is not None:
            return httpx.Client(timeout=self.timeout, headers=self._headers(), transport=self.transport), True
        if self._shared_client is None:  # only if reused after close()
            self._shared_client = httpx.Client(timeout=self.timeout, headers=self._headers())
        return self._shared_client, False

    def close(self) -> None:
        if self._shared_client is not None:
            self._shared_client.close()
            self._shared_client = None

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}

    def _request(self, path: str, params: dict[str, Any], max_age_s: int = 3600) -> tuple[Any, dict[str, Any]]:
        if not self.api_key:
            return {"__no_key__": True}, {"from_cache": False, "fetched_at": _iso_now(), "cache_age_s": 0}

        url = f"{self.base_url}{path}"
        key = cache_key(url, params)
        cached = cache_get(key, max_age_s=max_age_s)
        if cached is not None:
            return cached

        deadline = time.monotonic() + self.request_budget_s if self.request_budget_s > 0 else None
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            if deadline is not None and deadline - time.monotonic() <= 0:
                return {"__error__": "request budget exceeded"}, {
                    "from_cache": False,
                    "fetched_at": _iso_now(),
                    "cache_age_s": 0,
                }
            remaining = None if deadline is None else max(0.1, deadline - time.monotonic())
            timeout = self.timeout if remaining is None else min(self.timeout, remaining)
            client, should_close = self._get_client()
            try:
                try:
                    r = client.get(url, params=params, timeout=timeout)
                finally:
                    if should_close:
                        client.close()
                if r.status_code == 401:
                    return {"__error__": "401 Unauthorized", "status_code": 401}, {
                        "from_cache": False,
                        "fetched_at": _iso_now(),
                        "cache_age_s": 0,
                    }
                if r.status_code == 429 or 500 <= r.status_code < 600:
                    last_error = httpx.HTTPStatusError(
                        f"HTTP {r.status_code}", request=r.request, response=r
                    )
                    if attempt < self.retries:
                        backoff = 0.4 * (attempt + 1)
                        if deadline is not None and (deadline - time.monotonic()) <= backoff:
                            break
                        time.sleep(backoff)
                        continue
                r.raise_for_status()
                data = r.json()
                meta = cache_set(key, data)
                return data, meta
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.TransportError) as exc:
                last_error = exc
                if attempt < self.retries:
                    backoff = 0.4 * (attempt + 1)
                    if deadline is not None and (deadline - time.monotonic()) <= backoff:
                        break
                    time.sleep(backoff)
                    continue
                break
        return {"__error__": str(last_error or "unknown error")}, {
            "from_cache": False,
            "fetched_at": _iso_now(),
            "cache_age_s": 0,
        }

    def search(self, query: str, limit: int = 5) -> list[HalalResult]:
        data, meta = self._request("/v1/halal/search", {"q": query, "limit": limit}, max_age_s=3600)
        if isinstance(data, dict) and data.get("__no_key__"):
            return [
                HalalResult(
                    status="unknown",
                    source="ahmadsanusi-halal-api",
                    note="HALAL_API_KEY belum diisi; cek sertifikat halal dilewati (fallback ke label OBF).",
                    fetched_at=meta.get("fetched_at"),
                )
            ]
        if isinstance(data, dict) and data.get("__error__"):
            return [
                HalalResult(
                    status="unknown",
                    source="ahmadsanusi-halal-api",
                    note=f"Gagal cek halal API: {data['__error__']}",
                    fetched_at=meta.get("fetched_at"),
                )
            ]

        items = self._extract_items(data)
        if not items:
            return [
                HalalResult(
                    status="not_found",
                    source="ahmadsanusi-halal-api",
                    note="Tidak ada sertifikat halal cocok di hasil pencarian.",
                    fetched_at=meta.get("fetched_at"),
                    cache_age_s=meta.get("cache_age_s"),
                    raw=data if isinstance(data, dict) else {},
                )
            ]
        return [self._normalize(it, source="ahmadsanusi-halal-api", meta=meta) for it in items[:limit]]

    def search_bpom(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        data, meta = self._request("/v1/halal/bpom/search", {"q": query, "limit": limit}, max_age_s=86400)
        if isinstance(data, dict) and data.get("__no_key__"):
            return [
                {
                    "status": "unknown",
                    "source": "bpom-api",
                    "note": "HALAL_API_KEY belum diisi; cek BPOM API dilewati.",
                    "_meta": meta,
                }
            ]
        if isinstance(data, dict) and data.get("__error__"):
            return [
                {
                    "status": "unknown",
                    "source": "bpom-api",
                    "note": f"Gagal cek BPOM API: {data['__error__']}",
                    "_meta": meta,
                }
            ]
        items = self._extract_items(data)
        if not items:
            return [
                {
                    "status": "not_found",
                    "source": "bpom-api",
                    "note": "Tidak ada data BPOM cocok.",
                    "_meta": meta,
                }
            ]
        out = []
        for item in items[:limit]:
            item = dict(item)
            item.setdefault("source", "bpom-api")
            item["_meta"] = meta
            out.append(item)
        return out

    def _extract_items(self, data: Any) -> list[dict[str, Any]]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("data", "results", "items", "products"):
                v = data.get(key)
                if isinstance(v, list):
                    return [x for x in v if isinstance(x, dict)]
                if isinstance(v, dict):
                    for key2 in ("data", "results", "items", "records"):
                        vv = v.get(key2)
                        if isinstance(vv, list):
                            return [x for x in vv if isinstance(x, dict)]
            if any(k in data for k in ("nama_produk", "product_name", "no_sertifikat", "certificate_no")):
                return [data]
        return []

    def _normalize(
        self, it: dict[str, Any], source: str, meta: dict[str, Any] | None = None
    ) -> HalalResult:
        meta = meta or {}
        name = it.get("product_name") or it.get("nama_produk") or it.get("name")
        brand = it.get("brand") or it.get("merk") or it.get("produsen") or it.get("manufacturer")
        cert = (
            it.get("certificate_no")
            or it.get("no_sertifikat")
            or it.get("sertifikat")
            or it.get("cert_no")
        )
        issuer = it.get("issuer") or it.get("lembaga") or "BPJPH/MUI"
        valid_until = (
            it.get("valid_until")
            or it.get("expired_date")
            or it.get("tanggal_expired")
            or it.get("masa_berlaku")
            or it.get("exp_date")
        )
        raw_url = it.get("url") or it.get("link")
        public = is_public_url(raw_url)
        url = raw_url.strip() if public else None
        # Defense in depth: a certificate number without a valid public record
        # URL is not verifiable. Core applies the same rule, but the tool layer
        # should not emit `verified` on its own either.
        status = "verified" if (cert and public) else "needs_review"
        if not cert:
            note = "API mengembalikan record tanpa nomor sertifikat."
        elif not raw_url:
            note = "API memberi nomor sertifikat tanpa URL record publik; status needs_review."
        elif not public:
            note = (
                "API memberi URL record publik yang tidak valid (bukan http/https); "
                "status needs_review."
            )
        else:
            note = None
        evidence = Evidence(
            claim="halal_certificate",
            value=cert or name,
            source=source,
            url=url,
            url_kind="public_record" if url else "api_endpoint",
            fetched_at=meta.get("fetched_at"),
            cache_age_s=meta.get("cache_age_s"),
            confidence=0.9 if status == "verified" else 0.4,
            status=status,
            note=note,
        )
        return HalalResult(
            status=status,
            product_name=str(name) if name else None,
            brand=str(brand) if brand else None,
            certificate_no=str(cert) if cert else None,
            issuer=str(issuer) if issuer else None,
            valid_until=str(valid_until) if valid_until else None,
            source=source,
            evidence_url=url,
            fetched_at=meta.get("fetched_at"),
            cache_age_s=meta.get("cache_age_s"),
            evidence=evidence,
            raw=it,
        )
