from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote

import httpx

from agent.cache import cache_get, cache_key, cache_set
from agent.schemas import Product
from agent.settings import HTTP_RETRIES, OBF_BASE_URL, OBF_TIMEOUT_S, REQUEST_BUDGET_S, USER_AGENT


class OBFClient:
    def __init__(
        self,
        base_url: str | None = None,
        user_agent: str | None = None,
        timeout: float | None = None,
        retries: int | None = None,
        transport: httpx.BaseTransport | None = None,
        client: httpx.Client | None = None,
        request_budget_s: float | None = None,
    ):
        self.base_url = (base_url or OBF_BASE_URL).rstrip("/")
        self.headers = {"User-Agent": user_agent or USER_AGENT}
        self.timeout = OBF_TIMEOUT_S if timeout is None else timeout
        self.retries = HTTP_RETRIES if retries is None else retries
        self.request_budget_s = REQUEST_BUDGET_S if request_budget_s is None else request_budget_s
        self.transport = transport
        self._client = client
        self._owns_client = client is None and transport is None
        # Create eagerly: batch steps share this client across threads and a
        # lazy check-then-create would race and leak one of the clients.
        self._shared_client: httpx.Client | None = (
            None
            if client is not None or transport is not None
            else httpx.Client(
                timeout=self.timeout,
                headers=self.headers,
                follow_redirects=True,
            )
        )
        self.last_error: str | None = None
        self.last_meta: dict[str, Any] = {}
        self.last_queries_tried: list[str] = []

    def _get_client(self) -> tuple[httpx.Client, bool]:
        if self._client is not None:
            return self._client, False
        if self.transport is not None:
            return (
                httpx.Client(
                    timeout=self.timeout,
                    headers=self.headers,
                    follow_redirects=True,
                    transport=self.transport,
                ),
                True,
            )
        if self._shared_client is None:  # only if reused after close()
            self._shared_client = httpx.Client(
                timeout=self.timeout,
                headers=self.headers,
                follow_redirects=True,
            )
        return self._shared_client, False

    def close(self) -> None:
        if self._shared_client is not None:
            self._shared_client.close()
            self._shared_client = None

    def _remaining_budget_s(self, deadline: float | None) -> float | None:
        if deadline is None:
            return None
        return deadline - time.monotonic()

    def _budget_exceeded(self, deadline: float | None) -> bool:
        remaining = self._remaining_budget_s(deadline)
        return remaining is not None and remaining <= 0

    def _get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        max_age_s: int = 3600,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        self.last_error = None
        self.last_meta = {}
        key = cache_key(url, params)
        cached = cache_get(key, max_age_s=max_age_s)
        if cached is not None:
            self.last_meta = cached[1]
            return cached

        last_error: str | None = None
        for attempt in range(self.retries + 1):
            if self._budget_exceeded(deadline):
                self.last_error = "request budget exceeded"
                return {}, {"from_cache": False, "fetched_at": None, "cache_age_s": 0}
            remaining = self._remaining_budget_s(deadline)
            timeout = self.timeout if remaining is None else min(self.timeout, max(0.1, remaining))
            client, should_close = self._get_client()
            try:
                try:
                    r = client.get(url, params=params, timeout=timeout)
                finally:
                    if should_close:
                        client.close()
                if r.status_code == 404:
                    self.last_error = "HTTP 404 (not found)"
                    return {}, {
                        "from_cache": False,
                        "fetched_at": None,
                        "cache_age_s": 0,
                    }
                if r.status_code == 429 or 500 <= r.status_code < 600:
                    last_error = f"HTTP {r.status_code}"
                    if attempt < self.retries:
                        backoff = 0.4 * (attempt + 1)
                        if self._budget_exceeded(deadline) or (remaining is not None and remaining <= backoff):
                            break
                        time.sleep(backoff)
                        continue
                r.raise_for_status()
                data = r.json()
                meta = cache_set(key, data)
                self.last_meta = meta
                return data, meta
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.TransportError, ValueError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < self.retries:
                    backoff = 0.4 * (attempt + 1)
                    remaining = self._remaining_budget_s(deadline)
                    if remaining is not None and remaining <= backoff:
                        break
                    time.sleep(backoff)
                    continue
                break

        self.last_error = last_error or "unknown error"
        return {}, {"from_cache": False, "fetched_at": None, "cache_age_s": 0}

    def _query_variants(self, query: str) -> list[str]:
        """Deterministic query normalization for OBF's fragile free-text search.

        Keeps the original query first (preserves existing behavior), then tries
        light normalizations and token fallbacks. Never invents words.
        """
        q = " ".join(query.replace("-", " ").split()).strip()
        variants: list[str] = []
        seen: set[str] = set()

        def add(v: str) -> None:
            k = v.lower().strip()
            if k and k not in seen:
                seen.add(k)
                variants.append(v.strip())

        add(query)
        add(q)
        tokens = [t for t in q.split() if len(t) >= 3]
        if len(tokens) > 1:
            add(tokens[0])
            add(tokens[-1])
            add(" ".join(tokens[:2]))
        if len(tokens) > 2:
            add(" ".join(tokens[:3]))
        return variants

    def search(self, query: str, limit: int = 5) -> list[Product]:
        # cgi search works better for free-text than /api/v2/search for brand names
        url = f"{self.base_url}/cgi/search.pl"
        fields = (
            "code,product_name,product_name_en,brands,ingredients_text,ingredients_text_en,"
            "labels_tags,categories_tags,expiration_date,periods_after_opening,"
            "image_ingredients_url,url"
        )
        deadline = time.monotonic() + self.request_budget_s if self.request_budget_s > 0 else None

        def _run(q: str) -> list[Product]:
            params = {
                "search_terms": q,
                "search_simple": 1,
                "action": "process",
                "json": 1,
                "page_size": limit,
                "fields": fields,
            }
            data, meta = self._get_json(url, params=params, max_age_s=1800, deadline=deadline)
            return [self._normalize(p, meta) for p in data.get("products", [])]

        self.last_queries_tried = []
        variants = self._query_variants(query)
        # Keep deterministic fallback order but avoid burning the full budget on
        # many low-signal tail variants (the last ones are usually single tokens).
        if deadline is not None and len(variants) > 4:
            variants = variants[:4]
        for q in variants:
            if self._budget_exceeded(deadline):
                self.last_error = "request budget exceeded"
                break
            self.last_queries_tried.append(q)
            results = _run(q)
            if results:
                return results
        return []

    def search_with_trace(self, query: str, limit: int = 5) -> tuple[list[Product], list[str]]:
        """Same as :meth:`search`, but also returns the queries actually tried."""
        results = self.search(query, limit=limit)
        return results, list(getattr(self, "last_queries_tried", []))

    def get_by_barcode(self, barcode: str) -> Product | None:
        barcode = str(barcode or "").strip()
        if not barcode or len(barcode) > 64 or not re.fullmatch(r"[A-Za-z0-9_-]+", barcode):
            self.last_error = "invalid barcode"
            return None
        url = f"{self.base_url}/api/v2/product/{quote(barcode, safe='')}.json"
        params = {
            "fields": (
                "code,product_name,product_name_en,brands,ingredients_text,ingredients_text_en,"
                "labels_tags,categories_tags,expiration_date,periods_after_opening,"
                "image_ingredients_url,url"
            )
        }
        deadline = time.monotonic() + self.request_budget_s if self.request_budget_s > 0 else None
        data, meta = self._get_json(url, params=params, max_age_s=86400, deadline=deadline)
        p = data.get("product")
        if not p:
            return None
        return self._normalize(p, meta)

    def _normalize(self, p: dict[str, Any], meta: dict[str, Any] | None = None) -> Product:
        meta = meta or {}
        source_url = p.get("url")
        if source_url and not str(source_url).startswith("http"):
            source_url = f"{self.base_url}/{str(source_url).lstrip('/')}"
        if not source_url and p.get("code"):
            source_url = f"{self.base_url}/product/{p.get('code')}"

        fields = {
            "name": p.get("product_name") or p.get("product_name_en"),
            "brand": p.get("brands"),
            "ingredients_text": p.get("ingredients_text") or p.get("ingredients_text_en"),
            "labels": p.get("labels_tags") or [],
            "categories": p.get("categories_tags") or [],
            "expiration_date": p.get("expiration_date") or None,
            "period_after_opening": p.get("periods_after_opening") or None,
            "image_ingredients_url": p.get("image_ingredients_url"),
            "source_url": source_url,
        }
        quality: dict[str, str] = {}
        for field, value in fields.items():
            if value is None or value == "" or value == []:
                quality[field] = "missing"
            else:
                quality[field] = "present"

        return Product(
            barcode=str(p.get("code")) if p.get("code") else None,
            name=fields["name"],
            brand=fields["brand"],
            ingredients_text=fields["ingredients_text"],
            labels=fields["labels"],
            categories=fields["categories"],
            expiration_date=fields["expiration_date"],
            period_after_opening=fields["period_after_opening"],
            image_ingredients_url=fields["image_ingredients_url"],
            source_url=fields["source_url"],
            fetched_at=meta.get("fetched_at"),
            cache_age_s=meta.get("cache_age_s"),
            data_quality=quality,
            raw={k: v for k, v in p.items() if k in ("code", "product_name", "brands")},
        )
