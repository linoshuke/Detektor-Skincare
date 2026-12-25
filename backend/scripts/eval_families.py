"""Evaluate the deterministic ingredient-family layer.

Three different questions, reported separately so none is mistaken for another:

1. ``kb_consistency`` — feeding the 630 canonical behoss names back through the
   KB layer. This is a sanity check that the build script preserved labels, not
   a generalisation score.
2. ``rules_only`` — the pattern + OBF-function rules with behoss lookups
   disabled, compared against the 97 curated positives and 533 curated
   negatives. This is the real agreement test between two independent sources.
3. ``aliases`` and ``oov`` — whether aliases canonicalise consistently and how
   often the layer abstains on names it has never seen. Abstention is a feature:
   an undetermined family must never be reported as "free from".

Run: uv run python scripts/eval_families.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.tools.families import FamilyClassifier  # noqa: E402
from agent.tools.ingredients import IngredientKB, normalize_name  # noqa: E402

FAMILIES = ROOT / "data/ingredient_families.json"
INCI_CORPUS = ROOT / "eval/inci_corpus.csv"
OBF_CORPUS = ROOT / "data/obf_id_ingredient_corpus.csv"
OUT = ROOT / "eval/reports/family_eval.json"


def _per_family(expected: list[set[str]], predicted: list[set[str]], labels: list[str]) -> dict:
    out: dict[str, dict[str, float]] = {}
    for label in labels:
        tp = sum(1 for e, p in zip(expected, predicted) if label in e and label in p)
        fp = sum(1 for e, p in zip(expected, predicted) if label not in e and label in p)
        fn = sum(1 for e, p in zip(expected, predicted) if label in e and label not in p)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[label] = {
            "support": sum(1 for e in expected if label in e),
            "tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    return out


def _micro(expected: list[set[str]], predicted: list[set[str]]) -> dict:
    tp = sum(len(e & p) for e, p in zip(expected, predicted))
    fp = sum(len(p - e) for e, p in zip(expected, predicted))
    fn = sum(len(e - p) for e, p in zip(expected, predicted))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "micro_precision": round(precision, 4),
        "micro_recall": round(recall, 4),
        "micro_f1": round(f1, 4),
        "exact_set_match": round(
            sum(1 for e, p in zip(expected, predicted) if e == p) / max(len(expected), 1), 4
        ),
    }


def main() -> None:
    data = json.loads(FAMILIES.read_text(encoding="utf-8"))
    labels = [f["id"] for f in data["families"]]
    known = data["by_ingredient"]

    kb_clf = FamilyClassifier()
    rules_clf = FamilyClassifier(use_overlay=False)
    rules_clf.by_ingredient = {}
    rules_clf.aliases = {}

    names = sorted(known)
    expected = [set(known[n]["families"]) for n in names]

    kb_pred = [set(kb_clf.classify(n).families) for n in names]
    rule_res = [rules_clf.classify(n) for n in names]
    rule_pred = [set(r.families) for r in rule_res]

    alias_ok = 0
    alias_total = 0
    alias_misses: list[dict] = []
    for alias, canonical in sorted(data.get("aliases", {}).items()):
        alias_total += 1
        want = set(kb_clf.classify(canonical).families)
        got = set(kb_clf.classify(alias).families)
        if want == got:
            alias_ok += 1
        elif len(alias_misses) < 20:
            alias_misses.append({"alias": alias, "canonical": canonical, "want": sorted(want), "got": sorted(got)})

    # OOV / abstention on the hand-curated INCI corpus.
    def _corpus_metrics(clf: FamilyClassifier) -> tuple[dict, dict]:
        oov_rows: list[dict] = []
        if INCI_CORPUS.exists():
            with INCI_CORPUS.open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    name = normalize_name(
                        row.get("ingredient") or row.get("name") or row.get("inci") or ""
                    )
                    if name:
                        oov_rows.append({"name": name, "kind": row.get("stratum", "")})
        oov_res = [(row, clf.classify(row["name"])) for row in oov_rows]
        oov_unknown = [row["name"] for row, res in oov_res if res.source == "unknown"]
        oov_families = Counter(f for _r, res in oov_res for f in res.families)

        obf_unknown: list[str] = []
        obf_total = 0
        obf_with_family = 0
        obf_families = Counter()
        if OBF_CORPUS.exists():
            from agent.tools.ingredients import IngredientClassifier

            parser = IngredientClassifier()
            with OBF_CORPUS.open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    text = row.get("ingredients_text") or ""
                    if not text:
                        continue
                    for name in parser.split_ingredients(text):
                        obf_total += 1
                        res = clf.classify(name)
                        if res.source == "unknown":
                            obf_unknown.append(name)
                        else:
                            obf_with_family += 1
                            obf_families.update(res.families)

        oov = {
            "n": len(oov_rows),
            "abstained": len(oov_unknown),
            "abstention_rate": round(len(oov_unknown) / max(len(oov_rows), 1), 4),
            "families": dict(oov_families.most_common()),
            "unknown_examples": oov_unknown[:20],
        }
        obf = {
            "unique_ingredient_mentions": obf_total,
            "determined": obf_with_family,
            "determined_rate": round(obf_with_family / max(obf_total, 1), 4),
            "families": dict(obf_families.most_common()),
            "unknown_examples": sorted(set(obf_unknown))[:30],
        }
        return oov, obf

    base_clf = FamilyClassifier(use_overlay=False)
    oov_base, obf_base = _corpus_metrics(base_clf)
    oov_overlay, obf_overlay = _corpus_metrics(kb_clf)

    report = {
        "labels": labels,
        "kb_consistency": {
            "n": len(names),
            **_micro(expected, kb_pred),
            "note": "Canonical names through the KB layer; verifies the build, not generalisation.",
        },
        "rules_only": {
            "n": len(names),
            **_micro(expected, rule_pred),
            "per_family": _per_family(expected, rule_pred, labels),
            "coverage": round(
                sum(1 for r in rule_res if r.families) / max(len(rule_res), 1), 4
            ),
            "abstained": sum(1 for r in rule_res if r.source == "unknown"),
            "note": "behoss lookups disabled; pattern + OBF functions vs curated flags.",
        },
        "aliases": {
            "n": alias_total,
            "consistent": alias_ok,
            "consistency": round(alias_ok / max(alias_total, 1), 4),
            "misses": alias_misses,
        },
        "oov_corpus": {
            **oov_base,
            "tier": "baseline_no_overlay",
            "note": "Abstention on the INCI corpus without CureSkin/EU overlays.",
        },
        "obf_corpus": {
            **obf_base,
            "tier": "baseline_no_overlay",
            "note": "OBF Indonesia corpus coverage without CureSkin/EU overlays.",
        },
        "oov_corpus_overlay": {
            **oov_overlay,
            "tier": "overlay_enabled",
            "note": "Overlay-enabled run; includes CureSkin/EU flags, not a behoss benchmark score.",
        },
        "obf_corpus_overlay": {
            **obf_overlay,
            "tier": "overlay_enabled",
            "note": "Overlay-enabled run; includes CureSkin/EU flags, not a behoss benchmark score.",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "labels"}, indent=2)[:4000])
    print(f"Saved -> {OUT}")


if __name__ == "__main__":
    main()
