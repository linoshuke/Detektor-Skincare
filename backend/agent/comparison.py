from __future__ import annotations

from typing import Any

from rich.panel import Panel

from agent import assessments, resolution, verdict
from agent.context import AgentServices
from agent.schemas import (
    AgentReport,
    ComparisonReport,
    ComparisonRow,
    ComparisonSide,
    HitlEvent,
    Product,
)
from agent.support import add_product_evidence, now, record_match

COMPARE_CHECKS = ["check_halal", "check_bpom", "check_ingredients", "check_expiry"]


def _side_label(ref: dict[str, Any], index: int) -> str:
    return f"Produk {index}: {ref.get('product_name') or ref.get('raw')}"


def _resolve_side(
    ref: dict[str, Any],
    report: AgentReport,
    entities: dict[str, Any],
    query: str,
    services: AgentServices,
) -> tuple[Product | None, list[str], list[Product]]:
    ref_entities = {
        "brand": ref.get("brand"),
        "product_name": ref.get("product_name") or ref.get("raw"),
        "barcode": ref.get("barcode"),
    }
    missing: list[str] = []
    all_candidates: list[Product] = []
    product: Product | None = None

    if ref.get("barcode"):
        product = services.obf.get_by_barcode(str(ref["barcode"]))
        if product is None:
            if getattr(services.obf, "last_error", None):
                missing.append("openbeautyfacts_error")
            else:
                missing.append("barcode_tidak_ditemukan")
    else:
        candidates = services.obf.search(ref_entities["product_name"], limit=5)
        all_candidates.extend(candidates)
        if getattr(services.obf, "last_error", None):
            missing.append("openbeautyfacts_error")
        elif not candidates:
            missing.append("produk_tidak_ditemukan")
        resolved = resolution.resolve_product(
            candidates,
            ref_entities,
            query,
            report,
            services,
            set_global=False,
            add_evidence=False,
        )
        if resolved.product is None and resolved.status == "pending":
            missing.append("kandidat_ambigu")
            if report.hitl is None or report.hitl.status != "pending":
                report.hitl = HitlEvent(
                    action="select_candidate",
                    status="pending",
                    candidates=[
                        candidate.model_copy(update={"index": candidate.index})
                        for candidate in (resolved.candidates or [])
                    ],
                    note=(
                        f"Kandidat ambigu untuk produk: {ref_entities['product_name']}"
                    ),
                )
            report.missing_data.append("kandidat_ambigu")
        product = resolved.product

    return product, missing, all_candidates


def _conclusion(sides: list[ComparisonSide]) -> tuple[str, str, bool, bool]:
    complete = bool(sides) and all(side.product is not None for side in sides)
    unknown = any(side.risk in ("unknown", "insufficient_data") for side in sides)

    if not complete:
        return (
            "Perbandingan belum lengkap: satu atau lebih produk tidak berhasil diidentifikasi.",
            "low",
            complete,
            unknown,
        )
    if unknown:
        return (
            "Perbandingan tersedia, tetapi sebagian data masih unknown/insufficient; "
            "belum bisa menyimpulkan pemenang.",
            "medium",
            complete,
            unknown,
        )

    risks = [side.risk for side in sides]
    if len(set(risks)) == 1:
        conclusion = f"{len(sides)} produk memiliki kelas risiko yang sama ({risks[0]})."
    else:
        order = {"low": 0, "medium": 1, "high": 2, "unknown": 3, "insufficient_data": 4}
        best = min(risks, key=lambda risk: order.get(risk, 9))
        winners = [side.label for side in sides if side.risk == best]
        conclusion = "Risiko paling rendah: " + ", ".join(winners) + f" ({best})."
    confidence = "high" if all(side.confidence == "high" for side in sides) else "medium"
    return conclusion, confidence, complete, unknown


def row_status(values: list[str]) -> str:
    known = [value for value in values if value not in ("unknown", "missing", "insufficient_data")]
    if len(known) < len(values):
        return "unknown" if known else "missing"
    return "same" if len(set(known)) == 1 else "different"


def comparison_rows(sides: list[ComparisonSide], services: AgentServices) -> list[ComparisonRow]:
    evidence_by_id = {evidence.id: evidence for evidence in services.evidence.items}

    def pair(attribute: str, values: list[Any], status: str, claims: tuple[str, ...]) -> ComparisonRow:
        evidence_ids = [
            evidence_id
            for side in sides
            for evidence_id in side.evidence_ids
            if evidence_by_id.get(evidence_id) and evidence_by_id[evidence_id].claim in claims
        ]
        return ComparisonRow(
            attribute=attribute,
            left=values[0] if values else None,
            right=values[1] if len(values) > 1 else None,
            values=values,
            status=status,  # type: ignore[arg-type]
            evidence_ids=evidence_ids,
        )

    names = [side.product.name if side.product else None for side in sides]
    product_status = (
        "missing"
        if not names or not all(names)
        else ("same" if len(set(names)) == 1 else "different")
    )
    halal = [side.halal.status if side.halal else "missing" for side in sides]
    bpom = [side.bpom.status if side.bpom else "missing" for side in sides]
    expiry = [side.expiry.status if side.expiry else "missing" for side in sides]
    flags = [sorted({flag for item in side.ingredients for flag in item.flags}) for side in sides]
    risks = [side.risk for side in sides]

    return [
        pair("product", names, product_status, ("product_match",)),
        pair("halal", halal, row_status(halal), ("halal_status",)),
        pair("bpom", bpom, row_status(bpom), ("bpom_status",)),
        pair("expiry", expiry, row_status(expiry), ("expiry_status",)),
        pair("ingredient_flags", flags, "same" if len({tuple(x) for x in flags}) == 1 else "different", ("ingredient_analysis",)),
        pair("risk", risks, "same" if len(set(risks)) == 1 else "different", ("product_match", "halal_status", "bpom_status", "expiry_status", "ingredient_analysis")),
    ]


def run_compare(
    refs: list[dict[str, Any]],
    report: AgentReport,
    entities: dict[str, Any],
    query: str,
    services: AgentServices,
) -> ComparisonReport:
    if len(refs) < 2:
        if refs:
            ref = refs[0]
            label = ref.get("product_name") or ref.get("raw") or "produk itu"
            message = (
                f"Mau bandingkan {label} dengan produk apa? "
                "Sebutkan nama/brand atau barcode produk kedua."
            )
            report.missing_data.append("compare_butuh_produk_pembanding")
            report.entities["compare_base_ref"] = dict(ref)
            entities["compare_base_ref"] = dict(ref)
        else:
            message = "Butuh minimal dua produk untuk dibandingkan. Sebutkan dua nama produk/brand."
            report.missing_data.append("compare_butuh_dua_produk")
        report.clarifications.append(message)
        comp = ComparisonReport(conclusion=message, confidence="low")
        report.comparison = comp
        return comp

    if len(refs) > 3:
        report.clarifications.append("Lebih dari 3 produk; saya bandingkan 3 pertama.")

    sides: list[ComparisonSide] = []
    all_candidates: list[Product] = []

    for idx, ref in enumerate(refs[:3]):
        evidence_start = len(services.evidence.items)
        product, side_missing, candidates = _resolve_side(ref, report, entities, query, services)
        all_candidates.extend(candidates)

        if product is None:
            if not side_missing:
                side_missing.append("produk_tidak_ditemukan")
            sides.append(
                ComparisonSide(
                    label=_side_label(ref, idx + 1),
                    missing_data=list(dict.fromkeys(side_missing)),
                    evidence_ids=[evidence.id for evidence in services.evidence.items[evidence_start:]],
                )
            )
            continue

        ref_entities = {
            "brand": ref.get("brand"),
            "product_name": ref.get("product_name") or ref.get("raw"),
            "barcode": ref.get("barcode"),
        }
        match = record_match(product, ref_entities["product_name"], ref_entities["brand"])
        add_product_evidence(
            services.evidence,
            product,
            query,
            confidence=0.9,
            status="verified" if match in ("product", "unknown") else "needs_review",
        )

        side_report = AgentReport(query=query, intents=COMPARE_CHECKS, entities=entities)
        halal = assessments.get_halal(
            product, product.brand or product.name or query, side_report, services
        )
        bpom = assessments.get_bpom(product, product.name or query, side_report, services)
        ingredients = assessments.get_ingredients(product, side_report, services)
        expiry = assessments.get_expiry(product, side_report, services)
        side_missing.extend(side_report.missing_data)

        tmp = AgentReport(
            query=query,
            intents=COMPARE_CHECKS,
            product=product,
            halal=halal,
            bpom=bpom,
            ingredients=ingredients,
            expiry=expiry,
            missing_data=list(dict.fromkeys(side_missing)),
        )
        risk = verdict.build_verdict(tmp, services.evidence)
        sides.append(
            ComparisonSide(
                label=f"Produk {idx + 1}: {product.name or product.barcode}",
                product=product,
                halal=halal,
                bpom=bpom,
                expiry=expiry,
                ingredients=ingredients,
                risk=risk.get("overall_risk", "unknown"),
                confidence=risk.get("confidence", "low"),
                missing_data=list(dict.fromkeys(side_missing)),
                evidence_ids=[evidence.id for evidence in services.evidence.items[evidence_start:]],
            )
        )

    report.candidates = all_candidates
    conclusion, confidence, complete, unknown = _conclusion(sides)
    if not complete:
        report.missing_data.append("compare_produk_tidak_lengkap")
    evidence_status = "verified" if complete and not unknown else "needs_review"

    comp = ComparisonReport(
        sides=sides,
        rows=comparison_rows(sides, services),
        conclusion=conclusion,
        confidence=confidence,
        evidence_ids=services.evidence.ids_for(
            "product_match", "halal_status", "bpom_status", "expiry_status", "ingredient_analysis"
        ),
    )
    report.comparison = comp
    if sides and sides[0].product:
        report.product = sides[0].product
        report.halal = sides[0].halal
        report.bpom = sides[0].bpom
        report.ingredients = sides[0].ingredients
        report.expiry = sides[0].expiry

    services.evidence.add(
        "comparison",
        {"conclusion": conclusion, "confidence": confidence, "sides": [s.label for s in sides]},
        source="compare-engine",
        url=None,
        url_kind="none",
        fetched_at=now(),
        confidence=0.8 if confidence == "high" else 0.5,
        status=evidence_status,
        note=conclusion,
    )
    services.console.print(Panel(conclusion, title="Comparison"))
    return comp
