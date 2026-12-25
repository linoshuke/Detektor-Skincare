"""Freeze the measurement baseline before model/rule changes.

The manifest records checksums and the headline metrics so a later run can be
compared against exactly the same data and artifacts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/frozen/baseline_manifest.json"
OUT_V3 = ROOT / "eval/frozen/manifest_v3.json"
OUT_V4 = ROOT / "eval/frozen/manifest_v4.json"

FILES = [
    "eval/golden_intents_v2.csv",
    "eval/golden_intents_test.csv",
    "eval/golden_entities.csv",
    "eval/inci_corpus.csv",
    "eval/golden_scenarios.jsonl",
    "data/intent_dataset.csv",
    "data/ingredients_dataset.csv",
    "models/intent_clf.joblib",
    "models/ingredient_clf.joblib",
    "eval/reports/intent_baseline.json",
    "eval/reports/entity_baseline.json",
    "eval/reports/ingredient_coverage.json",
    "eval/reports/agent_e2e.json",
    "eval/reports/obf_audit.json",
    "eval/frozen/intent_test_first_run.json",
]

FILES_V3_EXTRA = [
    "NOTICE",
    "docs/DATASETS.md",
    "docs/REAL_QUERY_PROTOCOL.md",
    "data/obf_id_snapshot.jsonl",
    "data/obf_id_ingredient_corpus.csv",
    "data/ingredient_aliases.json",
    "data/comedogenic_kb.json",
    "data/ingredient_families.json",
    "data/brand_lexicon.json",
    "data/real_queries_template.csv",
    "models/intent_metrics.json",
    "eval/reports/family_eval.json",
    "eval/frozen/real_queries_manifest.json",
    "eval/reports/real_queries.json",
    "eval/reports/eval_all.json",
    "eval/reports/baseline_v3.md",
]



FILES_V4_EXTRA = [
    "data/bpom_cosmetics.jsonl.gz",
    "data/ingredient_flags_cureskin.json",
    "data/ingredient_functions_cosfunc.json",
    "data/eu_allergens_2023_1545.json",
    "data/sources/bpom_cosmetics.meta.json",
    "data/sources/cureskin.meta.json",
    "data/sources/cosfunc.meta.json",
    "data/sources/eu_allergens.meta.json",
    "data/licenses/CC0-1.0.txt",
    "data/licenses/CosFunc_HO_Apache-2.0.txt",
    "data/licenses/cureskin_CC-BY-4.0.txt",
    "data/licenses/eu_82_allergens_MIT.txt",
]

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--v3", action="store_true", help="write manifest_v3.json with the v3 data layer")
    group.add_argument("--v4", action="store_true", help="write manifest_v4.json with BPOM + ingredient overlays")
    args = ap.parse_args()

    extra = FILES_V3_EXTRA + FILES_V4_EXTRA if args.v4 else (FILES_V3_EXTRA if args.v3 else [])
    files = FILES + extra
    out = OUT_V4 if args.v4 else (OUT_V3 if args.v3 else OUT)
    version = 4 if args.v4 else (3 if args.v3 else 2)
    manifest = {
        "version": version,
        "frozen_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "label_spec": "docs/LABEL_SPEC.md",
        "data_card": "docs/DATASETS.md",
        "files": {},
        "metrics": {},
    }
    missing = []
    for rel in files:
        path = ROOT / rel
        if not path.exists():
            # Repo-root docs (NOTICE, docs/*) live one level above backend/.
            alt = ROOT.parent / rel
            if alt.exists():
                path = alt
        if not path.exists():
            missing.append(rel)
            continue
        manifest["files"][rel] = {
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }

    intent = load(ROOT / "eval/reports/intent_baseline.json")
    if intent:
        manifest["metrics"]["intent"] = {
            "n": intent.get("n"),
            "headline": intent.get("headline"),
            "test": intent.get("test"),
            "dev": intent.get("dev"),
            "leakage": {
                k: v for k, v in (intent.get("leakage") or {}).items() if k != "examples"
            },
            "honesty": intent.get("honesty"),
        }
    entity = load(ROOT / "eval/reports/entity_baseline.json")
    if entity:
        manifest["metrics"]["entity"] = {
            k: v for k, v in entity.items() if k not in ("details", "circularity_note")
        }
    ingredient = load(ROOT / "eval/reports/ingredient_coverage.json")
    if ingredient:
        manifest["metrics"]["ingredient"] = {
            "n": ingredient.get("n"),
            "all": {k: v for k, v in (ingredient.get("all") or {}).items() if k != "unknown_names_sample"},
            "by_stratum": {
                k: {kk: vv for kk, vv in v.items() if kk != "unknown_names_sample"}
                for k, v in (ingredient.get("by_stratum") or {}).items()
            },
        }
    e2e = load(ROOT / "eval/reports/agent_e2e.json")
    if e2e:
        manifest["metrics"]["agent_e2e"] = {
            "n": e2e.get("n"),
            "passed": e2e.get("passed"),
            "pass_rate": e2e.get("pass_rate"),
            "failure_count": e2e.get("failure_count"),
        }
    obf = load(ROOT / "eval/reports/obf_audit.json")
    if obf:
        manifest["metrics"]["obf_audit"] = {
            "n_cached_queries": obf.get("n_cached_queries"),
            "n_unique_products": obf.get("n_unique_products"),
            "zero_result_rate": obf.get("zero_result_rate"),
            "field_missing_rate": obf.get("field_missing_rate"),
            "ingredient_usable_rate": obf.get("ingredient_usable_rate"),
            "labels_halal_tagged": obf.get("labels_halal_tagged"),
        }

    if args.v3 or args.v4:
        model_metrics = load(ROOT / "models/intent_metrics.json")
        cal = (model_metrics.get("calibration") or {})
        if cal:
            manifest["metrics"]["intent_calibration"] = {
                "ece": cal.get("ece"),
                "ece_uncalibrated_sigmoid": cal.get("ece_uncalibrated_sigmoid"),
                "method": cal.get("method"),
                "cv": cal.get("cv"),
            }
        family = load(ROOT / "eval/reports/family_eval.json")
        if family:
            manifest["metrics"]["family"] = {
                "kb_consistency": family.get("kb_consistency"),
                "rules_only": family.get("rules_only"),
                "aliases": {k: v for k, v in (family.get("aliases") or {}).items() if k != "misses"},
                "oov_corpus": {
                    k: v for k, v in (family.get("oov_corpus") or {}).items()
                    if k != "unknown_examples"
                },
                "obf_corpus": {
                    k: v for k, v in (family.get("obf_corpus") or {}).items()
                    if k != "unknown_examples"
                },
                "oov_corpus_overlay": {
                    k: v for k, v in (family.get("oov_corpus_overlay") or {}).items()
                    if k != "unknown_examples"
                },
                "obf_corpus_overlay": {
                    k: v for k, v in (family.get("obf_corpus_overlay") or {}).items()
                    if k != "unknown_examples"
                },
            }
        real = load(ROOT / "eval/reports/real_queries.json")
        if real:
            manifest["metrics"]["real_queries"] = {
                k: v for k, v in real.items() if k != "errors"
            }
        eval_all = load(ROOT / "eval/reports/eval_all.json")
        if eval_all:
            manifest["metrics"]["eval_all"] = {
                k: v for k, v in eval_all.items() if k != "logs"
            }

    if missing:
        manifest["missing_files"] = missing
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"frozen_to": str(out), "version": manifest["version"], "missing": missing}, indent=2))


if __name__ == "__main__":
    main()
