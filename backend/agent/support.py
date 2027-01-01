from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from agent.evidence import EvidenceCollector
from agent.schemas import Evidence, HalalResult, Product

GENERIC_PRODUCT_WORDS = {
    "serum", "toner", "cream", "krim", "sunscreen", "sunblock", "moisturizer",
    "moisturiser", "cleanser", "wash", "facial", "mask", "lotion", "body",
    "face", "gel", "essence", "ampoule", "emulsion", "peeling", "exfoliator",
    "scrub", "lip", "lipstick", "cushion", "powder", "foundation", "primer",
    "skincare", "produk", "product", "varian", "series", "spf", "pa", "uv",
    "bright", "glow", "whitening", "acne", "oil", "dry", "sensitive", "normal",
}

MARKETING_WORDS = {
    "premium", "ajaib", "magic", "best", "terbaik", "super", "ultimate",
    "viral", "hits", "murah", "mahal", "recommended", "rekomendasi",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def preview(obj: Any, limit: int = 260) -> str:
    try:
        if hasattr(obj, "model_dump"):
            obj = obj.model_dump()
        text = json.dumps(obj, ensure_ascii=False, default=str)
    except Exception:
        text = str(obj)
    return text[:limit] + ("..." if len(text) > limit else "")


def tokens(text: str | None) -> set[str]:
    return {
        tok
        for tok in re.split(r"[^a-z0-9]+", str(text or "").lower())
        if len(tok) >= 3 and not tok.isdigit()
    }


def specific_tokens(text: str | None) -> set[str]:
    return {tok for tok in tokens(text) if tok not in GENERIC_PRODUCT_WORDS | MARKETING_WORDS}


def ingredient_status(items: list[Any]) -> str:
    if not items:
        return "insufficient_data"
    unknown = sum(1 for item in items if item.source in ("unknown", "model_low_confidence"))
    if unknown == len(items):
        return "insufficient_data"
    if unknown / len(items) > 0.5:
        return "needs_review"
    return "verified"


def record_match(product: Product | None, name: str | None, brand: str | None) -> str:
    if product is None:
        return "unknown"
    p_brand = tokens(product.brand)
    r_brand = tokens(brand)
    r_name = tokens(name)
    p_specific = specific_tokens(product.name) - p_brand
    r_specific = specific_tokens(name) - p_brand - r_brand
    brand_overlap = p_brand & (r_brand | r_name)
    name_overlap = p_specific & r_specific

    if brand_overlap and name_overlap:
        return "product"
    if name_overlap and (not r_brand or (p_brand & r_brand)):
        return "product"
    if brand_overlap:
        return "brand"
    if not (p_brand or p_specific) or not (r_brand or r_name):
        return "unknown"
    return "none"


def halal_with_status(
    chosen: HalalResult, status: str, note: str | None, url: str | None
) -> HalalResult:
    update: dict[str, Any] = {
        "status": status,
        "note": note,
        "evidence_url": url,
    }
    if chosen.evidence is not None:
        update["evidence"] = chosen.evidence.model_copy(
            update={
                "status": status,
                "note": note,
                "url": url,
                "url_kind": "public_record" if url else "api_endpoint",
            }
        )
    return chosen.model_copy(update=update)


def add_product_evidence(
    collector: EvidenceCollector,
    product: Product,
    query: str,
    confidence: float = 0.8,
    status: str = "verified",
    match_type: str | None = None,
    needs_verification: bool | None = None,
) -> Evidence:
    value: dict[str, Any] = {
        "query": query,
        "name": product.name,
        "brand": product.brand,
        "barcode": product.barcode,
    }
    if match_type is not None:
        value["match_type"] = match_type
    if needs_verification is not None:
        value["needs_verification"] = needs_verification
    return collector.add(
        "product_match",
        value,
        source="openbeautyfacts",
        url=product.source_url,
        url_kind="product_page",
        fetched_at=product.fetched_at,
        cache_age_s=product.cache_age_s,
        confidence=confidence,
        status=status,
    )
