"""Score the frozen real-query blind set (intent + brand only).

Behaviour labels (resolve/ambiguous/…) need the full agent and network fakes;
this script deliberately does not guess them. It reports:

* intent exact-set match and micro P/R/F1 with Wilson 95% CI,
* brand accuracy on rows that name a brand,
* false-brand rate on rows that must *not* produce a brand,
* a per-row error list for inspection.

Refuses to run unless the file checksum matches ``eval/frozen/real_queries_manifest.json``.

Run: uv run python scripts/eval_real_queries.py --input data/real_queries.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.tools.entities import extract_entities  # noqa: E402
from agent.tools.intent import IntentClassifier  # noqa: E402

DEFAULT_MANIFEST = ROOT / "eval/frozen/real_queries_manifest.json"
OUT = ROOT / "eval/reports/real_queries.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wilson(successes: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    phat = successes / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    margin = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return [round(max(0.0, centre - margin), 4), round(min(1.0, centre + margin), 4)]


def norm_label(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--split", choices=["all", "dev", "test"], default="all")
    args = ap.parse_args()

    if not args.manifest.exists():
        raise SystemExit("No frozen manifest. Run validate_real_queries.py --freeze first.")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    actual = sha256(args.input)
    if actual != manifest.get("sha256"):
        raise SystemExit(
            "Refusing to score: input checksum does not match the frozen manifest "
            f"({actual[:12]} != {str(manifest.get('sha256'))[:12]})."
        )

    with args.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if args.split != "all":
        rows = [r for r in rows if (r.get("split") or "").strip() == args.split]
    if not rows:
        raise SystemExit("no rows for the requested split")

    clf = IntentClassifier()
    tp = fp = fn = 0
    exact = 0
    brand_cases = brand_ok = 0
    no_brand_cases = false_brand = 0
    errors: list[dict] = []
    intent_support: Counter[str] = Counter()

    for row in rows:
        q = row["query"]
        expected = {x for x in (row.get("expected_intents") or "").split("|") if x}
        predicted = set(clf.predict(q))
        tp += len(expected & predicted)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        if expected == predicted:
            exact += 1
        else:
            errors.append(
                {"query": q, "expected": sorted(expected), "predicted": sorted(predicted)}
            )
        intent_support.update(expected)

        want_brand = norm_label(row.get("expected_brand") or "")
        got_brand = norm_label(extract_entities(q).get("brand") or "")
        if want_brand:
            brand_cases += 1
            if got_brand == want_brand:
                brand_ok += 1
        else:
            no_brand_cases += 1
            if got_brand:
                false_brand += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    report = {
        "n_rows": len(rows),
        "split": args.split,
        "sha256": actual,
        "intent": {
            "exact_match": round(exact / len(rows), 4),
            "exact_95ci": wilson(exact, len(rows)),
            "micro_precision": round(precision, 4),
            "micro_recall": round(recall, 4),
            "micro_f1": round(f1, 4),
            "support": dict(sorted(intent_support.items())),
            "error_count": len(errors),
        },
        "brand": {
            "named_cases": brand_cases,
            "accuracy": round(brand_ok / brand_cases, 4) if brand_cases else None,
            "accuracy_95ci": wilson(brand_ok, brand_cases) if brand_cases else None,
            "no_brand_cases": no_brand_cases,
            "false_brand_count": false_brand,
            "false_brand_rate": round(false_brand / no_brand_cases, 4) if no_brand_cases else None,
        },
        "behavior": {
            "scored": False,
            "reason": "Requires the full agent; use eval_agent.py with cassettes.",
        },
        "errors": errors,
        "note": "Single-analyst labels from real queries; not a two-annotator study.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "errors"}, indent=2))
    print(f"Saved -> {args.out}")


if __name__ == "__main__":
    main()
