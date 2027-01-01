from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from agent.context import AgentServices
from agent.schemas import AgentReport, HitlCandidate, HitlEvent, Product
from agent.support import add_product_evidence, specific_tokens, tokens


@dataclass
class ResolveResult:
    product: Optional[Product]
    ambiguous: bool
    status: str
    score: int = 0
    candidates: Optional[list[HitlCandidate]] = None


ScoredCandidate = tuple[int, int, Product, bool]


def score_candidates(
    candidates: list[Product], entities: dict[str, Any], query: str
) -> list[ScoredCandidate]:
    q = (entities.get("product_name") or query).lower()
    brand = (entities.get("brand") or "").lower()
    scored: list[ScoredCandidate] = []

    for idx, candidate in enumerate(candidates):
        score = 0
        name = ((candidate.name or "") + " " + (candidate.brand or "")).lower()
        brand_match = bool(brand and brand in name)
        if brand_match:
            score += 10
        elif brand:
            score -= 5
        for tok in q.split():
            if len(tok) >= 3 and tok in name:
                score += 2
        if candidate.ingredients_text:
            score += 2
        if candidate.barcode:
            score += 1
        scored.append((score, idx, candidate, brand_match))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return scored


def _ambiguity(
    scored: list[ScoredCandidate], entities: dict[str, Any], query: str
) -> tuple[bool, list[str]]:
    best_score, _best_idx, best, best_brand_match = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else -10**9
    brand = (entities.get("brand") or "").lower()
    gap = best_score - second_score

    ambiguous = False
    reasons: list[str] = []
    if len(scored) > 1 and gap <= 1:
        ambiguous = True
        reasons.append("skor kandidat berdekatan")
    if brand and not best_brand_match:
        ambiguous = True
        reasons.append("brand pada query tidak cocok dengan kandidat teratas")

    source = entities.get("product_name") or query
    q_all = tokens(source)
    q_specific = specific_tokens(source)
    best_specific = specific_tokens(f"{best.name or ''} {best.brand or ''}")
    specific_overlap = q_specific & best_specific
    brand_tokens = tokens(brand)
    q_nonbrand = q_specific - brand_tokens
    best_nonbrand = best_specific - brand_tokens
    extras = q_all - brand_tokens

    if not entities.get("barcode"):
        if not brand:
            if q_specific and not specific_overlap:
                ambiguous = True
                reasons.append("tidak ada kata produk spesifik yang cocok dengan kandidat")
            elif not q_specific:
                ambiguous = True
                reasons.append("query terlalu generik untuk memilih satu produk")
        elif best_brand_match:
            if q_nonbrand and not (q_nonbrand & best_nonbrand):
                ambiguous = True
                reasons.append("brand cocok tetapi kata varian tidak cocok dengan kandidat")
            elif not q_nonbrand and extras:
                cand_all = tokens(f"{best.name or ''} {best.brand or ''}") - brand_tokens
                if not (extras & cand_all):
                    ambiguous = True
                    reasons.append("hanya brand dan jenis produk yang disebut; varian belum spesifik")
            elif not extras:
                ambiguous = True
                reasons.append("query hanya menyebut brand; varian belum spesifik")

    if best_score < 2:
        ambiguous = True
        reasons.append("kecocokan teks terlalu lemah")
    if entities.get("barcode"):
        ambiguous = False

    return ambiguous, reasons


def _candidates(scored: list[ScoredCandidate]) -> list[HitlCandidate]:
    return [
        HitlCandidate(
            index=i + 1,
            name=candidate.name,
            brand=candidate.brand,
            barcode=candidate.barcode,
            score=score,
            selected=(
                candidate.barcode == scored[0][2].barcode
                and candidate.name == scored[0][2].name
            ),
        )
        for i, (score, _idx, candidate, _brand_match) in enumerate(scored[:5])
    ]


def _select(
    scored: list[ScoredCandidate], services: AgentServices
) -> tuple[Product | None, str | None]:
    if services.auto_select is not None:
        idx = services.auto_select - 1
        if 0 <= idx < len(scored):
            return scored[idx][2], "scripted"
        return None, None

    if not services.interactive:
        return None, None

    services.console.print("[yellow]Kandidat ambigu. Pilih salah satu:[/yellow]")
    for i, (_score, _idx, candidate, _brand_match) in enumerate(scored, start=1):
        services.console.print(
            f"  {i}. {candidate.name} ({candidate.brand}) "
            f"[{candidate.barcode}] score={_score}"
        )
    answer = str(services.input_fn("Pilih nomor kandidat (0=batalkan): ")).strip()
    if answer.isdigit() and 1 <= int(answer) <= len(scored):
        return scored[int(answer) - 1][2], "human"
    return None, None


def _pending(
    payload: list[HitlCandidate], reasons: list[str], best_score: int
) -> ResolveResult:
    return ResolveResult(
        product=None,
        ambiguous=True,
        status="pending",
        score=best_score,
        candidates=payload,
    )


def resolve_product(
    candidates: list[Product],
    entities: dict[str, Any],
    query: str,
    report: AgentReport,
    services: AgentServices,
    set_global: bool = True,
    add_evidence: bool = True,
) -> ResolveResult:
    if not candidates:
        if set_global:
            report.missing_data.append("produk_tidak_ditemukan_di_openbeautyfacts")
        return ResolveResult(product=None, ambiguous=False, status="not_found")

    scored = score_candidates(candidates, entities, query)
    best_score, _best_idx, best, best_brand_match = scored[0]
    ambiguous, reasons = _ambiguity(scored, entities, query)
    payload = _candidates(scored)
    brand = (entities.get("brand") or "").lower()

    if ambiguous and set_global:
        selected, selected_by = _select(scored, services)
        if selected is None:
            report.hitl = HitlEvent(
                action="select_candidate",
                status="pending",
                candidates=payload,
                note="; ".join(reasons),
            )
            report.missing_data.append("kandidat_ambigu")
            report.clarifications.append(
                "Kandidat produk ambigu. Pilih salah satu: "
                + "; ".join(
                    f"{c.index}. {c.name} ({c.brand}) [{c.barcode}]" for c in payload[:3]
                )
            )
            return _pending(payload, reasons, best_score)

        best = selected
        best_score = next(
            (
                score
                for score, _idx, candidate, _brand_match in scored
                if candidate.barcode == best.barcode and candidate.name == best.name
            ),
            best_score,
        )
        report.hitl = HitlEvent(
            action="select_candidate",
            status="selected",
            candidates=[
                candidate.model_copy(
                    update={
                        "selected": candidate.barcode == best.barcode
                        and candidate.name == best.name
                    }
                )
                for candidate in payload
            ],
            selected_barcode=best.barcode,
            selected_by=selected_by,
            note="; ".join(reasons),
        )
    elif ambiguous and not set_global:
        return _pending(payload, reasons, best_score)
    elif set_global:
        report.hitl = HitlEvent(
            action="select_candidate",
            status="not_required",
            candidates=payload[:3],
            selected_barcode=best.barcode,
            selected_by="rule",
        )

    if set_global:
        report.product = best
    if add_evidence:
        match_type = "exact" if best_brand_match else ("brand_mismatch" if brand else "name_only")
        add_product_evidence(
            services.evidence,
            best,
            query,
            confidence=0.95 if best_brand_match else 0.6,
            status="verified" if (best_brand_match or not brand) else "needs_review",
            match_type=match_type,
            needs_verification=bool(brand and not best_brand_match),
        )
    return ResolveResult(
        product=best,
        ambiguous=ambiguous,
        status="selected",
        score=best_score,
        candidates=payload,
    )
