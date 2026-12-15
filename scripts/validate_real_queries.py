"""Validate (and optionally freeze) the real-query blind set.

The set is written by the user from real interactions, scrubbed with
``scripts/scrub_real_queries.py``, then labelled against ``docs/LABEL_SPEC.md``.
This script enforces the schema and the honesty rules:

* vocabulary of intents and behaviours is closed;
* ``compare`` and ``clarify`` are exclusive labels;
* no duplicate queries (after whitespace/case normalisation);
* no residual PII (re-runs the scrubber and fails if it would redact anything);
* dev/test split exists and is roughly balanced;
* the frozen file contains at least ``--min-rows`` rows.

It never scores the model. Scoring lives in ``scripts/eval_real_queries.py``,
which refuses to run on a file whose checksum is not in the frozen manifest.

Usage
-----
    uv run python scripts/validate_real_queries.py --input data/real_queries.csv
    uv run python scripts/validate_real_queries.py --input data/real_queries.csv --freeze
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.scrub_real_queries import scrub  # noqa: E402

HEADER = [
    "query",
    "expected_intents",
    "expected_brand",
    "expected_product",
    "expected_behavior",
    "notes",
    "labeler",
    "split",
]
INTENTS = {
    "check_product",
    "check_ingredients",
    "check_halal",
    "check_expiry",
    "check_bpom",
    "compare",
    "clarify",
}
BEHAVIORS = {"resolve", "ambiguous", "insufficient_data", "compare", "clarify"}
SPLITS = {"dev", "test"}
MIN_ROWS_FREEZE = 50
DEFAULT_FROZEN = ROOT / "eval/frozen/real_queries_manifest.json"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate(path: Path, min_rows: int) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []

    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rows = list(reader)

    if header != HEADER:
        errors.append(f"header must be exactly {HEADER}, got {header}")
        return errors, warnings, {}

    if not rows:
        errors.append("file has no data rows")
        return errors, warnings, {}

    seen: set[str] = set()
    intent_counts: Counter[str] = Counter()
    behavior_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    labelers: Counter[str] = Counter()

    for i, row in enumerate(rows, start=2):
        q = (row.get("query") or "").strip()
        if not q:
            errors.append(f"line {i}: empty query")
            continue
        if _norm(q) in seen:
            errors.append(f"line {i}: duplicate query {q!r}")
        seen.add(_norm(q))

        intents = [x.strip() for x in (row.get("expected_intents") or "").split("|") if x.strip()]
        if not intents:
            errors.append(f"line {i}: expected_intents is empty")
        unknown = [x for x in intents if x not in INTENTS]
        if unknown:
            errors.append(f"line {i}: unknown intents {unknown}")
        if len(intents) != len(set(intents)):
            errors.append(f"line {i}: duplicate intent labels")
        if "compare" in intents and len(intents) > 1:
            errors.append(f"line {i}: compare must stand alone")
        if "clarify" in intents and len(intents) > 1:
            errors.append(f"line {i}: clarify must stand alone")

        behavior = (row.get("expected_behavior") or "").strip()
        if behavior not in BEHAVIORS:
            errors.append(f"line {i}: bad expected_behavior {behavior!r}")
        if behavior == "compare" and intents != ["compare"]:
            errors.append(f"line {i}: behavior=compare needs intents=['compare']")
        if behavior == "clarify" and intents != ["clarify"]:
            errors.append(f"line {i}: behavior=clarify needs intents=['clarify']")
        if behavior == "ambiguous" and not (
            (row.get("expected_brand") or "").strip()
            or (row.get("expected_product") or "").strip()
        ):
            warnings.append(f"line {i}: ambiguous without a brand/product reference")

        split = (row.get("split") or "").strip()
        if split not in SPLITS:
            errors.append(f"line {i}: bad split {split!r}")
        labeler = (row.get("labeler") or "").strip()
        if not labeler:
            warnings.append(f"line {i}: missing labeler")

        cleaned, redactions = scrub(q)
        if redactions:
            errors.append(
                f"line {i}: residual PII {sorted(redactions)} — run scrub_real_queries.py first"
            )
        if cleaned != q:
            errors.append(f"line {i}: query would be rewritten by the scrubber")

        intent_counts.update(intents)
        behavior_counts[behavior] += 1
        split_counts[split] += 1
        labelers[labeler] += 1

    if len(rows) < min_rows:
        msg = f"only {len(rows)} rows; freeze requires at least {min_rows}"
        errors.append(msg)

    if split_counts:
        dev, test = split_counts.get("dev", 0), split_counts.get("test", 0)
        total = dev + test
        if total and abs(dev - test) / total > 0.2:
            warnings.append(f"split imbalance: dev={dev} test={test} (target ~50/50)")
        if dev == 0 or test == 0:
            errors.append("both dev and test splits need at least one row")

    summary = {
        "rows": len(rows),
        "splits": dict(sorted(split_counts.items())),
        "intents": dict(sorted(intent_counts.items())),
        "behaviors": dict(sorted(behavior_counts.items())),
        "labelers": dict(sorted(labelers.items())),
        "sha256": sha256(path),
    }
    return errors, warnings, summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--freeze", action="store_true", help="write the frozen manifest")
    ap.add_argument("--frozen-out", type=Path, default=DEFAULT_FROZEN)
    ap.add_argument("--min-rows", type=int, default=MIN_ROWS_FREEZE)
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = ap.parse_args()

    errors, warnings, summary = validate(args.input, args.min_rows)
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    if not errors and not warnings:
        print("OK: schema, labels, splits, and PII checks passed")

    if args.strict and warnings:
        errors = errors + warnings

    if args.freeze:
        if errors:
            print("Refusing to freeze: fix the errors above first.")
            raise SystemExit(1)
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "file": str(args.input.as_posix()),
            **summary,
            "protocol": "docs/REAL_QUERY_PROTOCOL.md",
            "label_spec": "docs/LABEL_SPEC.md",
            "note": (
                "Single-analyst labels from real user queries. The test split must "
                "not be used for tuning. 50-100 rows, not a two-annotator study."
            ),
        }
        args.frozen_out.parent.mkdir(parents=True, exist_ok=True)
        args.frozen_out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Frozen -> {args.frozen_out}")

    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
