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
