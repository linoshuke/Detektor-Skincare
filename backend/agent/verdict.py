from __future__ import annotations

from typing import Any

from agent.evidence import EvidenceCollector
from agent.schemas import AgentReport
from agent.support import ingredient_status


def requested_checks(report: AgentReport) -> list[str]:
    intents = set(report.intents or [])
    return [
        label
        for label in ("halal", "bpom", "expiry", "ingredients")
        if f"check_{label}" in intents
    ]


def _medium(risk: str) -> str:
    return "medium" if risk == "low" else risk


def _flags(items: Any) -> list[str]:
    return list(dict.fromkeys(flag for item in items for flag in item.flags))


def build_verdict(report: AgentReport, evidence: EvidenceCollector) -> dict[str, Any]:
    report.evidence = evidence.items
    if report.comparison is not None:
        return build_compare_verdict(report, evidence)
    return build_single_verdict(report, evidence)


def build_single_verdict(report: AgentReport, evidence: EvidenceCollector) -> dict[str, Any]:
    statuses = {
        "halal": report.halal.status if report.halal else "unknown",
        "bpom": report.bpom.status if report.bpom else "unknown",
        "expiry": report.expiry.status if report.expiry else "unknown",
        "ingredients": ingredient_status(report.ingredients),
    }
    requested = requested_checks(report)
    unrequested = [key for key in statuses if key not in requested]
    flags = _flags(report.ingredients)
    product_ok = report.product is not None
    risk = "low"
    reasons: list[str] = []

    if "expiry" in requested:
        if statuses["expiry"] == "expired":
            risk = "high"
            reasons.append("produk terindikasi expired")
        elif statuses["expiry"] == "needs_review":
            risk = _medium(risk)
            reasons.append("format/tanggal expired perlu dicek manual")
        elif statuses["expiry"] == "unknown":
            reasons.append("tanggal expired/PAO belum tersedia")

    if "halal" in requested:
        halal_status = statuses["halal"]
        if halal_status in ("label_only", "needs_review"):
            risk = _medium(risk)
            reasons.append(f"status halal: {halal_status} (perlu verifikasi sertifikat)")
        elif halal_status == "not_found":
            risk = _medium(risk)
            reasons.append("sertifikat halal tidak ditemukan pada sumber yang dicek")
        elif halal_status == "unknown":
            reasons.append("status halal belum bisa diverifikasi (sumber/key tidak tersedia)")
        elif halal_status == "cert_expired":
            risk = _medium(risk)
            reasons.append("sertifikat halal terindikasi kedaluwarsa")

    if "bpom" in requested:
        bpom_status = statuses["bpom"]
        if bpom_status in ("needs_review", "not_found"):
            risk = _medium(risk)
            reasons.append(
                "status BPOM perlu review"
                if bpom_status == "needs_review"
                else "data BPOM tidak ditemukan pada sumber yang dicek"
            )
        elif bpom_status == "unknown":
            reasons.append("status BPOM belum bisa diverifikasi")

    if "ingredients" in requested:
        if flags:
            risk = _medium(risk)
            reasons.append("ada bahan yang perlu diperhatikan")
        if statuses["ingredients"] == "needs_review":
            risk = _medium(risk)
            reasons.append("sebagian besar komposisi belum dikenali; perlu review manual")
        elif not report.ingredients:
            reasons.append("komposisi tidak tersedia; bahan belum bisa dianalisis")

    critical_unknown = [
        key
        for key in requested
        if statuses[key] in ("unknown", "insufficient_data")
    ]

    if not product_ok:
        risk = "insufficient_data"
        reasons = ["produk belum teridentifikasi"]
    elif "klarifikasi_diperlukan" in report.missing_data:
        risk = "unknown"
        reasons = ["butuh klarifikasi produk dari user"]
    elif risk == "low" and critical_unknown:
        risk = "unknown"
        reasons.append("sebagian pemeriksaan yang diminta belum bisa diverifikasi")
    elif risk == "low" and not requested:
        reasons.append("hanya identifikasi produk; aspek halal/BPOM/expired/bahan tidak diminta")

    present = int(product_ok) + sum(
        1 for key in requested if statuses[key] not in ("unknown", "insufficient_data")
    )
    total = 1 + len(requested)
    ratio = present / total if total else 0.0
    confidence = "high" if ratio >= 0.9 else ("medium" if ratio >= 0.6 else "low")

    claims = [
        {
            "claim": "product_match",
            "value": report.product.name if report.product else None,
            "status": "verified" if report.product else "not_found",
            "evidence_ids": evidence.ids_for("product_match"),
        }
    ]
    for key in requested:
        claims.append(
            {
                "claim": key if key != "ingredients" else "ingredient_analysis",
                "value": statuses[key],
                "status": statuses[key],
                "evidence_ids": evidence.ids_for(
                    "ingredient_analysis" if key == "ingredients" else f"{key}_status"
                ),
            }
        )

    return {
        "scope": "single_product",
        "overall_risk": risk,
        "halal": statuses["halal"],
        "bpom": statuses["bpom"],
        "expiry": statuses["expiry"],
        "ingredient_flags": flags,
        "reasons": reasons,
        "confidence": confidence,
        "claims": claims,
        "critical_unknown": critical_unknown,
        "requested": requested,
        "not_requested": unrequested,
        "note": "Verdict berbasis data yang tersedia. Bukan klaim medis/hukum; verifikasi ke kemasan & sumber resmi (BPOM/BPJPH).",
    }


def build_compare_verdict(report: AgentReport, evidence: EvidenceCollector) -> dict[str, Any]:
    comp = report.comparison
    assert comp is not None
    sides = comp.sides
    risks = [side.risk for side in sides]
    complete = bool(sides) and all(side.product is not None for side in sides)
    if not complete:
        risk = "insufficient_data"
    elif len(set(risks)) == 1:
        risk = risks[0]
    else:
        risk = "mixed"

    claims: list[dict[str, Any]] = []
    evidence_by_id = {item.id: item for item in evidence.items}

    def side_evidence_ids(side, claim: str) -> list[str]:
        return [
            evidence_id
            for evidence_id in side.evidence_ids
            if evidence_by_id.get(evidence_id) and evidence_by_id[evidence_id].claim == claim
        ]

    for i, side in enumerate(sides, start=1):
        claims.append(
            {
                "claim": f"side_{i}_product",
                "value": side.product.name if side.product else None,
                "status": "verified" if side.product else "not_found",
                "evidence_ids": side_evidence_ids(side, "product_match"),
            }
        )
        for attr, result in (
            ("halal", side.halal),
            ("bpom", side.bpom),
            ("expiry", side.expiry),
        ):
            claims.append(
                {
                    "claim": f"side_{i}_{attr}",
                    "value": result.status if result else "missing",
                    "status": result.status if result else "insufficient_data",
                    "evidence_ids": side_evidence_ids(side, f"{attr}_status"),
                }
            )
        claims.append(
            {
                "claim": f"side_{i}_ingredients",
                "value": ingredient_status(side.ingredients),
                "status": ingredient_status(side.ingredients),
                "evidence_ids": side_evidence_ids(side, "ingredient_analysis"),
            }
        )

    confidence = (
        "high"
        if complete and len(set(risks)) == 1 and all(side.confidence == "high" for side in sides)
        else ("medium" if complete else "low")
    )
    reasons = [comp.conclusion] + [
        f"{side.label}: risiko {side.risk}" for side in sides
    ]
    return {
        "scope": "compare",
        "overall_risk": risk,
        "halal": "per_side",
        "bpom": "per_side",
        "expiry": "per_side",
        "ingredient_flags": _flags(
            ingredient for side in sides for ingredient in side.ingredients
        ),
        "reasons": reasons,
        "confidence": confidence,
        "claims": claims,
        "critical_unknown": [
            side.label
            for side in sides
            if side.risk in ("unknown", "insufficient_data")
        ],
        "requested": ["halal", "bpom", "expiry", "ingredients"],
        "not_requested": [],
        "comparison": {
            "conclusion": comp.conclusion,
            "confidence": comp.confidence,
            "sides": [{"label": side.label, "risk": side.risk} for side in sides],
            "rows": [row.model_dump() for row in comp.rows],
        },
        "note": "Verdict perbandingan. Bukan klaim medis/hukum; verifikasi ke kemasan & sumber resmi (BPOM/BPJPH).",
    }
