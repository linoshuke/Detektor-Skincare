from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Product(BaseModel):
    barcode: Optional[str] = None
    name: Optional[str] = None
    brand: Optional[str] = None
    ingredients_text: Optional[str] = None
    labels: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    expiration_date: Optional[str] = None
    period_after_opening: Optional[str] = None
    image_ingredients_url: Optional[str] = None
    source_url: Optional[str] = None
    fetched_at: Optional[str] = None
    cache_age_s: Optional[int] = None
    data_quality: dict[str, str] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)


class Evidence(BaseModel):
    id: str = ""
    claim: str
    value: Any = None
    source: str = "unknown"
    url: Optional[str] = None
    url_kind: Literal[
        "public_record", "api_endpoint", "product_page", "taxonomy", "user_input", "none"
    ] = "none"
    fetched_at: Optional[str] = None
    cache_age_s: Optional[int] = None
    confidence: float = 0.0
    status: Literal[
        "verified",
        "label_only",
        "not_found",
        "unknown",
        "needs_review",
        "expired",
        "cert_expired",
        "ok",
        "insufficient_data",
    ] = "unknown"
    note: Optional[str] = None


class HalalResult(BaseModel):
    status: Literal[
        "verified", "label_only", "not_found", "unknown", "needs_review", "cert_expired"
    ] = "unknown"
    product_name: Optional[str] = None
    brand: Optional[str] = None
    certificate_no: Optional[str] = None
    issuer: Optional[str] = None
    valid_until: Optional[str] = None
    source: str = "unknown"
    evidence_url: Optional[str] = None
    note: Optional[str] = None
    fetched_at: Optional[str] = None
    cache_age_s: Optional[int] = None
    evidence: Optional[Evidence] = None
    raw: dict[str, Any] = Field(default_factory=dict)


class BpomResult(BaseModel):
    status: Literal["verified", "not_found", "unknown", "needs_review"] = "unknown"
    notification_no: Optional[str] = None
    product_name: Optional[str] = None
    brand: Optional[str] = None
    registrant: Optional[str] = None
    valid_until: Optional[str] = None
    source: str = "unknown"
    evidence_url: Optional[str] = None
    note: Optional[str] = None
    fetched_at: Optional[str] = None
    cache_age_s: Optional[int] = None
    evidence: Optional[Evidence] = None
    raw: dict[str, Any] = Field(default_factory=dict)


class IngredientAnalysis(BaseModel):
    name: str
    functions: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    flags: list[str] = Field(default_factory=list)
    source: str = "local_model"
    # Deterministic safety families (fragrance, sulfates, parabens, ...). An
    # empty list with family_source="unknown" is an abstention, not "safe".
    families: list[str] = Field(default_factory=list)
    family_source: str = "unknown"


class ExpiryResult(BaseModel):
    status: Literal["ok", "expired", "unknown", "needs_review"] = "unknown"
    expiration_date: Optional[str] = None
    period_after_opening: Optional[str] = None
    note: Optional[str] = None
    evidence: Optional[Evidence] = None


class StepLog(BaseModel):
    step: int
    tool: str
    args: dict[str, Any]
    ok: bool
    started_at: str
    duration_ms: int
    result_preview: str
    source: Optional[str] = None
    decision: Optional[str] = None
    evidence_ids: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class HitlCandidate(BaseModel):
    index: int
    name: Optional[str] = None
    brand: Optional[str] = None
    barcode: Optional[str] = None
    score: int = 0
    selected: bool = False


class HitlEvent(BaseModel):
    action: str = "select_candidate"
    status: Literal["not_required", "pending", "selected", "approved", "rejected"] = "not_required"
    candidates: list[HitlCandidate] = Field(default_factory=list)
    selected_barcode: Optional[str] = None
    selected_by: Optional[str] = None
    created_at: str = Field(default_factory=_now)
    approved_at: Optional[str] = None
    note: Optional[str] = None


class ComparisonSide(BaseModel):
    label: str
    product: Optional[Product] = None
    halal: Optional[HalalResult] = None
    bpom: Optional[BpomResult] = None
    expiry: Optional[ExpiryResult] = None
    ingredients: list[IngredientAnalysis] = Field(default_factory=list)
    risk: str = "unknown"
    confidence: str = "low"
    missing_data: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class ComparisonRow(BaseModel):
    attribute: str
    left: Any = None
    right: Any = None
    values: list[Any] = Field(default_factory=list)
    status: Literal[
        "verified", "unknown", "missing", "mixed", "different", "same"
    ] = "unknown"
    evidence_ids: list[str] = Field(default_factory=list)
    note: Optional[str] = None


class ComparisonReport(BaseModel):
    sides: list[ComparisonSide] = Field(default_factory=list)
    rows: list[ComparisonRow] = Field(default_factory=list)
    conclusion: str = "Belum bisa dibandingkan; data belum cukup."
    confidence: str = "low"
    evidence_ids: list[str] = Field(default_factory=list)


class AgentReport(BaseModel):
    query: str
    intents: list[str] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    candidates: list[Product] = Field(default_factory=list)
    product: Optional[Product] = None
    halal: Optional[HalalResult] = None
    bpom: Optional[BpomResult] = None
    expiry: Optional[ExpiryResult] = None
    ingredients: list[IngredientAnalysis] = Field(default_factory=list)
    verdict: dict[str, Any] = Field(default_factory=dict)
    missing_data: list[str] = Field(default_factory=list)
    steps: list[StepLog] = Field(default_factory=list)
    clarifications: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    hitl: Optional[HitlEvent] = None
    comparison: Optional[ComparisonReport] = None
    inherited_context: Optional[dict[str, Any]] = None
    data_quality: dict[str, Any] = Field(default_factory=dict)
    reply: str = ""
    reply_source: Literal["llm", "template"] = "template"
    follow_ups: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=_now)
