"""Entity extraction evaluation on a human-style golden set.

This replaces the old 40-case circular list. It still uses the same gazetteer,
so brand accuracy is partly circular; the report says so explicitly and adds
abstention/compare-reference checks that the old script did not cover.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.tools.entities import extract_entities

GOLD = Path("eval/golden_entities.csv")
OUT = Path("eval/reports/entity_baseline.json")


def _bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def main() -> None:
    rows: list[dict] = []
    with GOLD.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(row)

    brand_ok = 0
    barcode_ok = 0
    clarify_ok = 0
    name_ok = 0
    ref_ok = 0
    ref_count_ok = 0
    details: list[dict] = []
    ref_cases = 0
    name_cases = 0

    for row in rows:
        text = row["text"]
        expected_brand = row.get("brand") or None
        expected_barcode = row.get("barcode") or None
        expected_clarify = _bool(row.get("needs_clarification", "false"))
        expected_refs = [x for x in (row.get("ref_brands") or "").split("|") if x]
        min_refs = int(row.get("min_refs") or 0)

        got = extract_entities(text)
        got_brand = got.get("brand")
        got_barcode = got.get("barcode")
        got_clarify = bool(got.get("needs_clarification"))
        refs = got.get("product_refs") or []
        got_ref_brands = [r.get("brand") for r in refs if r.get("brand")]

        brand_match = got_brand == expected_brand
        barcode_match = got_barcode == expected_barcode
        clarify_match = got_clarify == expected_clarify
        brand_ok += int(brand_match)
        barcode_ok += int(barcode_match)
        clarify_ok += int(clarify_match)

        if expected_brand and min_refs == 0:
            name_cases += 1
            name = (got.get("product_name") or "").lower()
            # A brand-only query legitimately yields just the brand as the name.
            if expected_brand in name and (
                len(name.split()) >= 2 or name.strip() == expected_brand
            ):
                name_ok += 1

        if min_refs > 0:
            ref_cases += 1
            ref_count_ok += int(len(refs) >= min_refs)
            if set(got_ref_brands) == set(expected_refs):
                ref_ok += 1

        details.append(
            {
                "id": row.get("id"),
                "text": text,
                "expected": {
                    "brand": expected_brand,
                    "barcode": expected_barcode,
                    "needs_clarification": expected_clarify,
                    "ref_brands": expected_refs,
                    "min_refs": min_refs,
                },
                "got": {
                    "brand": got_brand,
                    "barcode": got_barcode,
                    "needs_clarification": got_clarify,
                    "product_name": got.get("product_name"),
                    "ref_brands": got_ref_brands,
                    "n_refs": len(refs),
                },
                "ok": {
                    "brand": brand_match,
                    "barcode": barcode_match,
                    "clarify": clarify_match,
                },
            }
        )

    n = len(rows)
    report = {
        "n": n,
        "golden_file": str(GOLD),
        "brand_accuracy": round(brand_ok / n, 3),
        "barcode_accuracy": round(barcode_ok / n, 3),
        "clarify_accuracy": round(clarify_ok / n, 3),
        "name_contains_brand_rate": round(name_ok / name_cases, 3) if name_cases else None,
        "compare_ref_set_accuracy": round(ref_ok / ref_cases, 3) if ref_cases else None,
        "compare_ref_count_rate": round(ref_count_ok / ref_cases, 3) if ref_cases else None,
        "n_name_cases": name_cases,
        "n_compare_cases": ref_cases,
        "circularity_note": (
            "Brand expectations use the same gazetteer as the extractor, so brand accuracy "
            "is an upper bound. Clarify and compare-reference metrics are less circular."
        ),
        "details": details,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()
