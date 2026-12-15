"""Build the offline end-to-end scenario set.

Scenarios are deliberately data-driven: each row describes the injected API
behaviour (ok/empty/timeout/401/mismatch/no_url/ambiguous/expired) and the
invariants the agent must preserve. No network, no LLM.

Run: python scripts/build_scenarios.py
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path("eval/golden_scenarios.jsonl")


def scn(
    sid: str,
    category: str,
    query: str,
    *,
    obf: dict | None = None,
    halal: dict | None = None,
    user_data: dict | None = None,
    auto_select: int | None = None,
    save_reports: bool = True,
    auto_approve: bool = True,
    expect: dict | None = None,
) -> dict:
    return {
        "id": sid,
        "category": category,
        "query": query,
        "obf": obf or {},
        "halal": halal or {},
        "user_data": user_data or {},
        "auto_select": auto_select,
        "save_reports": save_reports,
        "auto_approve": auto_approve,
        "expect": expect or {},
    }


SCENARIOS: list[dict] = [
    scn(
        "S01",
        "halal_ok",
        "cek halal wardah uv shield",
        expect={
            "intents": ["check_product", "check_halal"],
            "risk": ["low"],
            "halal_status": ["verified"],
            "saved": True,
            "evidence_claims": ["search_result", "product_match", "halal_status"],
            "evidence_status": {"product_match": ["verified"], "halal_status": ["verified"]},
            "evidence_url_kinds": {"halal_status": ["public_record"]},
        },
    ),
    scn(
        "S02",
        "halal_missing_key",
        "cek halal wardah uv shield",
        halal={"halal_mode": "no_key"},
        expect={
            "risk": ["unknown"],
            "halal_status": ["unknown"],
            "evidence_status": {"halal_status": ["unknown"]},
            "not_verified": ["halal_status"],
        },
    ),
    scn(
        "S03",
        "halal_401",
        "cek halal wardah uv shield",
        halal={"halal_mode": "401"},
        expect={
            "risk": ["unknown"],
            "halal_status": ["unknown"],
            "not_verified": ["halal_status"],
            "saved": True,
        },
    ),
    scn(
        "S04",
        "halal_timeout",
        "cek halal wardah uv shield",
        halal={"halal_mode": "timeout"},
        expect={
            "risk": ["unknown"],
            "halal_status": ["unknown"],
            "not_verified": ["halal_status"],
        },
    ),
    scn(
        "S05",
        "halal_mismatch",
        "cek halal wardah uv shield",
        halal={"halal_mode": "mismatch"},
        expect={
            "risk": ["medium"],
            "halal_status": ["needs_review"],
            "evidence_status": {"halal_status": ["needs_review"]},
            "not_verified": ["halal_status"],
        },
    ),
    scn(
        "S06",
        "halal_brand_only",
        "cek halal wardah uv shield",
        halal={"halal_mode": "brand_only"},
        expect={
            "risk": ["medium"],
            "halal_status": ["needs_review"],
            "not_verified": ["halal_status"],
        },
    ),
    scn(
        "S07",
        "bpom_no_url",
        "cek bpom wardah uv shield",
        halal={"bpom_mode": "no_url"},
        expect={
            "risk": ["medium"],
            "bpom_status": ["needs_review"],
            "evidence_status": {"bpom_status": ["needs_review"]},
            "evidence_url_kinds": {"bpom_status": ["api_endpoint"]},
            "not_verified": ["bpom_status"],
        },
    ),
    scn(
        "S08",
        "bpom_empty",
        "cek bpom wardah uv shield",
        halal={"bpom_mode": "empty"},
        expect={
            "risk": ["medium"],
            "bpom_status": ["not_found"],
            "not_verified": ["bpom_status"],
        },
    ),
    scn(
        "S09",
        "bpom_401",
        "cek bpom wardah uv shield",
        halal={"bpom_mode": "401"},
        expect={
            "risk": ["unknown"],
            "bpom_status": ["unknown"],
            "not_verified": ["bpom_status"],
        },
    ),
    scn(
        "S10",
        "obf_timeout",
        "cek halal somethinc niacinamide serum",
        obf={"mode": "error"},
        expect={
            "risk": ["insufficient_data"],
            "product": False,
            "missing_required": ["openbeautyfacts_error"],
            "evidence_status": {"search_result": ["unknown"]},
            "not_verified": ["product_match", "halal_status"],
            "saved": True,
        },
    ),
    scn(
        "S11",
        "obf_empty",
        "cek halal somethinc niacinamide serum",
        obf={"mode": "empty"},
        expect={
            "risk": ["insufficient_data"],
            "product": False,
            "missing_required": ["produk_tidak_ditemukan_di_openbeautyfacts"],
            "missing_absent": ["openbeautyfacts_error"],
            "evidence_status": {"search_result": ["not_found"]},
        },
    ),
    scn(
        "S12",
        "obf_malformed",
        "cek halal wardah uv shield",
        obf={"mode": "malformed"},
        expect={
            "risk": ["insufficient_data"],
            "hitl_status": ["pending"],
            "missing_required": ["kandidat_ambigu"],
            "saved": False,
            "save_blocked_reason_contains": "ambigu",
            "candidates_min": 1,
        },
    ),
    scn(
        "S13",
        "ambiguous_pending",
        "cek halal wardah uv shield",
        obf={"ambiguous": True},
        expect={
            "risk": ["insufficient_data"],
            "hitl_status": ["pending"],
            "candidates_min": 2,
            "missing_required": ["kandidat_ambigu"],
            "saved": False,
            "save_blocked_reason_contains": "ambigu",
        },
    ),
    scn(
        "S14",
        "ambiguous_resolved",
        "cek halal wardah uv shield",
        obf={"ambiguous": True},
        auto_select=2,
        expect={
            "risk": ["low"],
            "halal_status": ["verified"],
            "hitl_selected_by": ["scripted"],
            "product_name_contains": "Wardah UV Shield Aqua Fresh Essence",
            "saved": True,
            "evidence_status": {"product_match": ["verified"]},
        },
    ),
    scn(
        "S15",
        "barcode_missing",
        "cek barcode 8999999999999",
        obf={"mode": "missing_barcode"},
        expect={
            "risk": ["insufficient_data"],
            "product": False,
            "missing_required": ["detail_produk_tidak_ditemukan"],
            "not_verified": ["product_match"],
        },
    ),
    scn(
        "S16",
        "barcode_ok",
        "cek halal barcode 8998866200123",
        expect={
            "intents": ["check_product", "check_halal"],
            "risk": ["low"],
            "product": True,
            "product_name_contains": "Wardah UV Shield",
            "halal_status": ["verified"],
            "saved": True,
        },
    ),
    scn(
        "S17",
        "expiry_expired",
        "masih aman gak hanasui lip cream expired 2025",
        obf={"expired": True},
        expect={
            "intents": ["check_product", "check_expiry"],
            "risk": ["high"],
            "expiry_status": ["expired"],
            "evidence_status": {"expiry_status": ["expired"]},
            "evidence_url_kinds": {"expiry_status": ["product_page"]},
            "saved": True,
        },
    ),
    scn(
        "S18",
        "expiry_unknown",
        "cek expired hanasui lip cream",
        obf={"no_expiry": True},
        expect={
            "risk": ["unknown"],
            "expiry_status": ["unknown"],
            "missing_required": ["tanggal_expired_tidak_tersedia"],
        },
    ),
    scn(
        "S19",
        "expiry_needs_review",
        "cek expired hanasui lip cream",
        obf={"expiry_override": "2028"},
        expect={
            "risk": ["medium"],
            "expiry_status": ["needs_review"],
        },
    ),
    scn(
        "S20",
        "user_expiry_fallback",
        "cek expired hanasui lip cream",
        obf={"no_expiry": True},
        user_data={"expiry": "2030-01-01"},
        expect={
            "risk": ["low"],
            "expiry_status": ["ok"],
            "evidence_status": {"expiry_status": ["ok"]},
            "evidence_url_kinds": {"expiry_status": ["user_input"]},
            "saved": True,
        },
    ),
    scn(
        "S21",
        "user_ingredients_fallback",
        "cek kandungan hanasui lip cream",
        obf={"no_ingredients": True},
        user_data={
            "ingredients_text": "Aqua, Alcohol Denat, Fragrance, Methylparaben, Glycerin"
        },
        expect={
            "risk": ["medium"],
            "flags_include": ["fragrance/perfuming", "alcohol_check", "paraben"],
            "evidence_status": {"ingredient_analysis": ["label_only"]},
            "evidence_url_kinds": {"ingredient_analysis": ["user_input"]},
            "saved": True,
        },
    ),
    scn(
        "S22",
        "ingredients_unavailable",
        "cek kandungan hanasui lip cream",
        obf={"no_ingredients": True},
        expect={
            "risk": ["unknown"],
            "ingredients_count": 0,
            "missing_required": ["komposisi_tidak_tersedia"],
            "evidence_status": {"ingredient_analysis": ["insufficient_data"]},
        },
    ),
    scn(
        "S23",
        "product_only_scoped",
        "cek wardah uv shield",
        expect={
            "intents": ["check_product"],
            "risk": ["low"],
            "requested": [],
            "not_requested": ["halal", "bpom", "expiry", "ingredients"],
            "evidence_absent_claims": [
                "halal_status",
                "bpom_status",
                "expiry_status",
                "ingredient_analysis",
            ],
            "calls_empty": ["halal"],
            "saved": True,
        },
    ),
    scn(
        "S24",
        "compare_ok",
        "bandingkan wardah uv shield dan emina bright stuff serum",
        expect={
            "intents": ["compare"],
            "risk": ["medium"],
            "side_count": 2,
            "sides_complete": True,
            "evidence_status": {"comparison": ["verified"]},
            "missing_required": [],
            "saved": True,
        },
    ),
    scn(
        "S25",
        "compare_incomplete",
        "bandingkan wardah uv shield dan serum ajaib premium",
        expect={
            "risk": ["insufficient_data"],
            "side_count": 2,
            "sides_complete": False,
            "missing_required": ["compare_produk_tidak_lengkap"],
            "saved": False,
            "save_blocked_reason_contains": "ambigu",
        },
    ),
    scn(
        "S26",
        "compare_one_ref",
        "bandingkan brand yang bagus",
        expect={
            "intents": ["compare"],
            "risk": ["insufficient_data"],
            "missing_required": ["compare_butuh_dua_produk"],
            "saved": False,
            "save_blocked_reason_contains": "dua produk",
            "comparison_conclusion_contains": "minimal dua",
        },
    ),
    scn(
        "S27",
        "compare_three",
        "bandingkan wardah uv shield, azarine hydrasoothe, dan carasun solar smart",
        expect={
            "intents": ["compare"],
            "side_count": 3,
            "sides_complete": True,
            "saved": True,
            "comparison_conclusion_contains": "Risiko paling rendah",
        },
    ),
    scn(
        "S28",
        "clarify",
        "cek",
        expect={
            "intents": ["clarify"],
            "risk": ["insufficient_data"],
            "missing_required": ["klarifikasi_diperlukan"],
            "saved": False,
            "save_blocked_reason_contains": "klarifikasi",
            "calls_empty": ["halal"],
            "evidence_claims": [],
        },
    ),
    scn(
        "S29",
        "halal_label_only",
        "cek halal emina bright stuff serum",
        obf={"halal_label": True},
        halal={"halal_mode": "empty"},
        expect={
            "risk": ["medium"],
            "halal_status": ["label_only"],
            "evidence_status": {"halal_status": ["label_only"]},
            "not_verified": ["halal_status"],
            "saved": True,
        },
    ),
    scn(
        "S30",
        "ingredient_flags",
        "cek kandungan emina bright stuff serum",
        expect={
            "risk": ["medium"],
            "flags_include": ["fragrance/perfuming", "alcohol_check", "paraben"],
            "evidence_status": {"ingredient_analysis": ["verified"]},
            "saved": True,
        },
    ),
]


def main() -> None:
    ids = [s["id"] for s in SCENARIOS]
    assert len(ids) == len(set(ids)), "duplicate scenario id"
    assert len(SCENARIOS) == 30, f"expected 30 scenarios, got {len(SCENARIOS)}"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for s in SCENARIOS:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"wrote {OUT} ({len(SCENARIOS)} scenarios)")


if __name__ == "__main__":
    main()
