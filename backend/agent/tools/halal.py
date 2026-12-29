from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import httpx

from agent.cache import cache_get, cache_key, cache_set
from agent.schemas import Evidence, HalalResult
from agent.settings import HALAL_API_BASE, HALAL_API_KEY, HALAL_TIMEOUT_S, HTTP_RETRIES, REQUEST_BUDGET_S

_MAX_REDIRECTS = 3
_REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _origin(url: str) -> tuple[str, str, int | None]:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    default_port = 443 if scheme == "https" else 80
    return scheme, (parsed.hostname or "").lower(), parsed.port or default_port


def _same_origin(left: str, right: str) -> bool:
    return _origin(left) == _origin(right)


def is_public_url(url: str | None) -> bool:
    """Return True only for valid public HTTP(S) URLs.

    This is used as defense-in-depth before marking a certificate/registration as
    `verified`: a record must be traceable to a public source URL, not merely a
    guessed endpoint string.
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
    if parsed.scheme not in ("http", "https"):
        return False
    if not parsed.netloc:
        return False
    if any(ch.isspace() for ch in candidate):
        return False
    return True


def _halal_record_url(cert_no: str | None) -> str | None:
    if not cert_no:
        return None
    return f"https://bpjph.halal.go.id/cari/sertifikat?no_regis={quote(str(cert_no).strip())}"


def _bpom_record_url(notification_no: str | None) -> str | None:
    if not notification_no:
        return None
    # Public BPOM search page filtered by registration number (HTTP 200). It is a
    # traceable public record page, but verification still depends on match checks.
    return f"https://cekbpom.pom.go.id/all-produk?keyword={quote(str(notification_no).strip())}"


class HalalClient:
    """Client for the halal/BPOM API configured by HALAL_API_BASE.

    Default upstream is https://api.ahmadsanusi.com (requires X-API-Key).
    Handles missing key / 401 / timeout / 5xx / empty results without raising, so the
    agent or silently pretending that a product is verified.
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
        retries: int | None = None,
        request_budget_s: float | None = None,
        transport: httpx.BaseTransport | None = None,
        client: httpx.Client | None = None,
    ):
        self.base_url = (base_url or HALAL_API_BASE or "https://api.ahmadsanusi.com").rstrip("/")
        raw_key = HALAL_API_KEY if api_key is None else api_key
        self.api_key = (str(raw_key).strip() or None)
        self.timeout = timeout if timeout is not None else float(HALAL_TIMEOUT_S)
        self.retries = retries if retries is not None else max(0, int(HTTP_RETRIES))
        self.request_budget_s = (
            request_budget_s if request_budget_s is not None else max(0.0, float(REQUEST_BUDGET_S))
        )
        self._transport = transport
        self._client = client
        self._shared_client: httpx.Client | None = client if client is not None else self._build_client()

    def _build_client(self) -> httpx.Client:
        kwargs: dict[str, Any] = {
            "follow_redirects": False,
            "headers": {"Accept": "application/json"},
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def _get_client(self) -> tuple[httpx.Client, bool]:
        if self._client is not None:
            return self._client, False
        if self._shared_client is not None:
            return self._shared_client, False
        return self._build_client(), True

    def close(self) -> None:
        if self._shared_client is not None:
            self._shared_client.close()
            self._shared_client = None

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}

    def _error_meta(self) -> dict[str, Any]:
        return {"from_cache": False, "fetched_at": _iso_now(), "cache_age_s": 0}

    def _retry_wait(self, attempt: int, deadline: float | None) -> bool:
        if attempt >= self.retries:
            return False
        backoff = 0.4 * (attempt + 1)
        if deadline is not None and (deadline - time.monotonic()) <= backoff:
            return False
        time.sleep(backoff)
        return True

    def _fetch(
        self,
        client: httpx.Client,
        url: str,
        params: dict[str, Any],
        timeout: float,
        deadline: float | None,
    ) -> tuple[httpx.Response | None, str | None]:
        current_url = url
        current_params: dict[str, Any] | None = params
        for hop in range(_MAX_REDIRECTS + 1):
            if deadline is not None and deadline - time.monotonic() <= 0:
                return None, "request budget exceeded"
            response = client.get(
                current_url,
                params=current_params,
                headers=self._headers(),
                timeout=timeout,
                follow_redirects=False,
            )
            if response.status_code not in _REDIRECT_STATUS_CODES:
                return response, None
            location = response.headers.get("location")
            if not location:
                return None, f"HTTP {response.status_code} redirect without Location"
            if hop >= _MAX_REDIRECTS:
                return None, "too many redirects"
            next_url = urljoin(str(response.url), location)
            try:
                same_origin = _same_origin(self.base_url, next_url)
            except ValueError:
                return None, "invalid redirect location"
            if not same_origin:
                return None, "blocked cross-origin redirect"
            current_url, current_params = next_url, None
        return None, "too many redirects"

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
                return {"__error__": "request budget exceeded"}, self._error_meta()
            remaining = None if deadline is None else max(0.1, deadline - time.monotonic())
            timeout = self.timeout if remaining is None else min(self.timeout, remaining)
            client, should_close = self._get_client()
            try:
                try:
                    r, fetch_error = self._fetch(client, url, params, timeout, deadline)
                finally:
                    if should_close:
                        client.close()
                if fetch_error is not None:
                    return {"__error__": fetch_error}, self._error_meta()
                assert r is not None
                if r.status_code == 401:
                    return {"__error__": "401 Unauthorized", "status_code": 401}, self._error_meta()
                if r.status_code == 429 or 500 <= r.status_code < 600:
                    last_error = httpx.HTTPStatusError(
                        f"HTTP {r.status_code}", request=r.request, response=r
                    )
                    if self._retry_wait(attempt, deadline):
                        continue
                    break
                r.raise_for_status()
                try:
                    data = r.json()
                except ValueError:
                    last_error = ValueError("Invalid JSON response")
                    if self._retry_wait(attempt, deadline):
                        continue
                    break
                meta = cache_set(key, data)
                return data, meta
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.TransportError) as exc:
                last_error = exc
                if self._retry_wait(attempt, deadline):
                    continue
                break
        return {"__error__": str(last_error or "unknown error")}, self._error_meta()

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
            # Normalize upstream ahmadsanusi field names to the internal shape.
            if not item.get("nomor_reg") and not item.get("nie") and not item.get("notification_no"):
                reg = item.get("nomor_registrasi") or item.get("nomor_izin_edar")
                if reg:
                    item["notification_no"] = str(reg)
            if not item.get("nama_produk") and item.get("product_name"):
                item["nama_produk"] = item["product_name"]
            if not item.get("merk") and item.get("merek"):
                item["merk"] = item["merek"]
            if not item.get("pendaftar") and item.get("nama_produsen"):
                item["pendaftar"] = item["nama_produsen"]
            if not item.get("valid_until") and item.get("tgl_kadaluwarsa"):
                item["valid_until"] = item["tgl_kadaluwarsa"]
            # Attach a public traceable record URL when missing (BPOM search page).
            reg_no = item.get("notification_no") or item.get("nomor_reg") or item.get("nie")
            raw_url = item.get("url") or item.get("link")
            if not raw_url:
                built = _bpom_record_url(str(reg_no) if reg_no else None)
                if built:
                    item["url"] = built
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
            if any(
                k in data
                for k in (
                    "nama_produk",
                    "product_name",
                    "no_sertifikat",
                    "nomor_sertifikat",
                    "certificate_no",
                    "nomor_registrasi",
                )
            ):
                return [data]
        return []

    def _normalize(
        self, it: dict[str, Any], source: str, meta: dict[str, Any] | None = None
    ) -> HalalResult:
        meta = meta or {}
        name = it.get("product_name") or it.get("nama_produk") or it.get("name")
        brand = (
            it.get("brand")
            or it.get("merk")
            or it.get("merek")
            or it.get("produsen")
            or it.get("manufacturer")
            or it.get("nama_produsen")
            or it.get("pelaku_usaha")
        )
        cert = (
            it.get("certificate_no")
            or it.get("no_sertifikat")
            or it.get("nomor_sertifikat")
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
            or it.get("tgl_expired")
        )
        raw_url = it.get("url") or it.get("link")
        # Build a traceable public BPJPH search URL when upstream does not provide one.
        if not raw_url and cert:
            raw_url = _halal_record_url(str(cert))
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
