from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from agent.schemas import AgentReport, Product
from agent.tools.entities import has_specific_product

# Marker stored on entities when product identity came from the active check in
# the same chat session rather than from the current message.
CONTEXT_IDENTITY_SOURCE = "conversation_context"


def product_from_report(report: dict[str, Any] | None) -> Product | None:
    """Return the product snapshot recorded on a completed check report.

    Comparison reports set ``report.product`` to their first side; those must
    never seed a follow-up because there is no single active product.
    """
    if not isinstance(report, dict) or report.get("comparison"):
        return None
    raw_product = report.get("product")
    if not isinstance(raw_product, dict):
        return None
    try:
        product = Product.model_validate(raw_product)
    except ValidationError:
        return None
    if not any((product.barcode, product.name, product.brand)):
        return None
    return product


def ref_from_product(product: Product) -> dict[str, Any]:
    """Build a compare ref from an active single-product snapshot."""
    return {
        "raw": product.name or product.brand or product.barcode or "produk tadi",
        "brand": product.brand,
        "product_name": product.name or product.brand,
        "barcode": product.barcode,
    }


def ref_from_entities(entities: dict[str, Any], query: str) -> dict[str, Any] | None:
    barcode = entities.get("barcode")
    brand = entities.get("brand")
    name = entities.get("product_name") or entities.get("brand")
    if not any((barcode, brand, name)):
        return None
    return {
        "raw": query,
        "brand": brand,
        "product_name": name,
        "barcode": barcode,
    }


def product_from_ref(ref: Any) -> Product | None:
    if not isinstance(ref, dict):
        return None
    try:
        product = Product(
            barcode=ref.get("barcode"),
            name=ref.get("product_name") or ref.get("raw"),
            brand=ref.get("brand"),
        )
    except ValidationError:
        return None
    if not any((product.barcode, product.name, product.brand)):
        return None
    return product


def _same_ref(left: dict[str, Any], right: dict[str, Any]) -> bool:
    if left.get("barcode") and right.get("barcode"):
        return str(left["barcode"]) == str(right["barcode"])
    left_name = str(left.get("product_name") or left.get("raw") or "").strip().lower()
    right_name = str(right.get("product_name") or right.get("raw") or "").strip().lower()
    return bool(left_name and left_name == right_name)


def compare_refs_for_turn(
    query: str,
    fresh_entities: dict[str, Any],
    entities: dict[str, Any],
    context_product: Product | None,
) -> list[dict[str, Any]]:
    """Resolve explicit compare refs against the active product in the session.

    "Bandingkan dengan produk lain" has zero refs, "bandingkan Azarine" has one
    ref, and an in-progress compare clarification receives the second product
    on the next turn. In all three cases the active product is side one.
    """
    refs = list(entities.get("compare_refs") or entities.get("product_refs") or [])
    if not refs and has_specific_product(query, fresh_entities):
        ref = ref_from_entities(fresh_entities, query)
        if ref is not None:
            refs = [ref]
    base = ref_from_product(context_product) if context_product is not None else None
    if len(refs) == 1 and base is not None and not _same_ref(refs[0], base):
        return [base, refs[0]]
    if not refs and base is not None:
        return [base]
    return refs


def inherit_entities(query: str, entities: dict[str, Any], product: Product | None) -> dict[str, Any]:
    """Carry only product identity into a follow-up that names no product.

    A message naming a new brand/barcode/BPOM/product starts a fresh identity;
    verdict and evidence are never copied from the previous check.
    """
    if product is None or has_specific_product(query, entities):
        return entities
    inherited = dict(entities)
    if product.barcode:
        inherited["barcode"] = product.barcode
    if product.brand:
        inherited["brand"] = product.brand
        inherited["brand_match"] = "context"
    name = product.name or product.brand
    if name:
        inherited["product_name"] = name
    inherited["needs_clarification"] = False
    inherited["confidence"] = max(float(inherited.get("confidence") or 0.0), 0.7)
    inherited["product_identity_source"] = CONTEXT_IDENTITY_SOURCE
    return inherited


def effective_intents(
    query: str, intents: list[str], product: Product | None, classifier: Any
) -> list[str]:
    """Resolve domain intent for a follow-up that omitted the product name.

    The intent classifier treats short/ambiguous queries as ``clarify`` when no
    product is mentioned. With an inherited product identity, a follow-up like
    "halal nggak?" still carries a domain cue and must run that check instead.
    """
    if product is None or "clarify" not in intents:
        return intents
    anchor = product.name or product.brand
    if not anchor:
        return intents
    return classifier.predict(f"{anchor} {query}")


def apply_inherited_provenance(
    report: AgentReport, *, context_check_id: str | None, product: Product | None
) -> None:
    """Record which check supplied the inherited product identity, if any."""
    if not context_check_id or report.entities.get("product_identity_source") != CONTEXT_IDENTITY_SOURCE:
        return
    report.inherited_context = {
        "check_id": context_check_id,
        "product": {
            "barcode": product.barcode if product else None,
            "name": product.name if product else None,
            "brand": product.brand if product else None,
        },
    }
