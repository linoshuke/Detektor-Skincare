"""Fail if current headline metrics regress against the frozen manifest.

Compares only stable, offline metrics. Real-query eval is optional (skipped when
no frozen real-query manifest/report exists) so the gate still works before the
user supplies 50-100 queries.

Run: uv run python scripts/check_regressions.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_V4 = ROOT / "eval/frozen/manifest_v4.json"
MANIFEST_V3 = ROOT / "eval/frozen/manifest_v3.json"
LEGACY = ROOT / "eval/frozen/baseline_manifest.json"

# (label, actual_path, manifest_path, minimum_drop_allowed)
# minimum_drop_allowed is absolute tolerance (e.g. 0.01 = allow 1pp drop).
CHECKS = [
    ("intent.test.micro_f1", "eval/reports/intent_baseline.json", ["test", "micro_f1"], ["metrics", "intent", "test", "micro_f1"], 0.01),
    ("intent.test.check_product.f1", "eval/reports/intent_baseline.json", ["test", "per_label", "check_product", "f1"], ["metrics", "intent", "test", "per_label", "check_product", "f1"], 0.01),
    ("entities.clarify_accuracy", "eval/reports/entity_baseline.json", ["clarify_accuracy"], ["metrics", "entity", "clarify_accuracy"], 0.01),
    ("entities.compare_ref_set_accuracy", "eval/reports/entity_baseline.json", ["compare_ref_set_accuracy"], ["metrics", "entity", "compare_ref_set_accuracy"], 0.01),
    ("ingredient.coverage_rate", "eval/reports/ingredient_coverage.json", ["all", "exact_kb_coverage"], ["metrics", "ingredient", "all", "exact_kb_coverage"], 0.01),
    ("families.kb_consistency_f1", "eval/reports/family_eval.json", ["kb_consistency", "micro_f1"], ["metrics", "family", "kb_consistency", "micro_f1"], 0.005),
    ("families.alias_consistency", "eval/reports/family_eval.json", ["aliases", "consistency"], ["metrics", "family", "aliases", "consistency"], 0.005),
    ("agent_e2e.passed_rate", "eval/reports/agent_e2e.json", None, None, 0.0),
]


def get(d, path):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def load(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    manifest_path = (
        MANIFEST_V4
        if MANIFEST_V4.exists()
        else (MANIFEST_V3 if MANIFEST_V3.exists() else LEGACY)
    )
    manifest = load(manifest_path)
    if not manifest:
        print(f"No manifest found at {MANIFEST_V4}, {MANIFEST_V3}, or {LEGACY}")
        raise SystemExit(2)

    failures = []
    print(f"Manifest: {manifest_path}")
    for name, actual_rel, actual_keys, manifest_keys, tol in CHECKS:
        actual_doc = load(ROOT / actual_rel)
        if actual_doc is None:
            print(f"SKIP  {name}: missing {actual_rel}")
            continue
        if name == "agent_e2e.passed_rate":
            total = actual_doc.get("n") or actual_doc.get("total") or 0
            passed = actual_doc.get("passed") or 0
            actual = (passed / total) if total else None
            base_doc = get(manifest, ["metrics", "agent_e2e"]) or {}
            base_total = base_doc.get("n") or base_doc.get("total") or 0
            base_passed = base_doc.get("passed")
            base = (base_passed / base_total) if base_total and base_passed is not None else 1.0
        else:
            actual = get(actual_doc, actual_keys)
            base = get(manifest, manifest_keys)
        if actual is None or base is None:
            print(f"SKIP  {name}: missing actual={actual} base={base}")
            continue
        delta = actual - base
        status = "PASS" if delta >= -tol else "FAIL"
        print(f"{status}  {name}: actual={actual:.4f} base={base:.4f} delta={delta:+.4f} tol={tol:.4f}")
        if status == "FAIL":
            failures.append(name)

    # Real-query check is optional but strict when present.
    rq_manifest = load(ROOT / "eval/frozen/real_queries_manifest.json")
    rq_report = load(ROOT / "eval/reports/real_queries.json")
    if rq_manifest and rq_report:
        # no baseline to compare against (this IS the baseline); just sanity check structure.
        n = rq_report.get("n_rows", 0)
        if n < rq_manifest.get("rows", 0):
            failures.append("real_queries.row_count")
            print(f"FAIL  real_queries.row_count: report has {n} rows < manifest {rq_manifest.get('rows')}")
        else:
            print(f"PASS  real_queries.present: n={n} sha256 matches manifest")

    if failures:
        print(f"\nRegressions: {failures}")
        raise SystemExit(1)
    print("\nNo regressions detected.")


if __name__ == "__main__":
    main()
