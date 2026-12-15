"""Scrub personally identifying text from raw user queries before annotation.

Run this *before* a query enters the labelled set. It only rewrites the
``query`` column; every other column is copied through unchanged.

What gets redacted
------------------
* e-mail addresses, @handles, URLs
* Indonesian phone numbers (``08…``, ``+62…``)
* 16-digit national ID numbers (NIK)
* explicit name introductions (``nama saya …``, ``aku …`` is left alone)
* order/invoice numbers (``pesanan``/``order`` followed by 6+ digits)

What is deliberately preserved
------------------------------
* barcodes and BPOM notification numbers — they identify the *product* the
  user is asking about, which is the whole point of the query.
* city names on their own (too ambiguous to redact safely; the protocol asks
  labelers not to add addresses).

Usage
-----
    uv run python scripts/scrub_real_queries.py \
        --input raw_queries.csv --output data/real_queries_scrubbed.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[email]"),
    ("url", re.compile(r"\bhttps?://\S+|\bwww\.\S+", re.IGNORECASE), "[url]"),
    ("phone", re.compile(r"(?<!\d)(?:\+62|62|0)8\d{7,11}(?!\d)"), "[phone]"),
    ("nik", re.compile(r"(?<!\d)\d{16}(?!\d)"), "[nik]"),
    ("handle", re.compile(r"(?<![\w@])@[A-Za-z0-9_.]{2,}"), "[handle]"),
    (
        "name",
        re.compile(
            r"\b(?:nama\s+saya|namaku|nama\s+aku|my\s+name\s+is)\s+"
            r"[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3}",
            re.IGNORECASE,
        ),
        "[name]",
    ),
    (
        "order",
        re.compile(
            r"\b(?:pesanan|order|invoice|resi|no\.?\s*pemesanan)\s*[:#-]?\s*[A-Z0-9-]{6,}\b",
            re.IGNORECASE,
        ),
        "[order]",
    ),
]


def scrub(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    out = text
    for name, pattern, replacement in RULES:
        out, n = pattern.subn(replacement, out)
        if n:
            counts[name] = counts.get(name, 0) + n
    return out, counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--log", type=Path, default=None)
    args = ap.parse_args()

    with args.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit("input has no rows")
    if "query" not in rows[0]:
        raise SystemExit("input needs a 'query' column")

    total: dict[str, int] = {}
    changed = 0
    for row in rows:
        original = row.get("query") or ""
        cleaned, counts = scrub(original)
        row["query"] = cleaned
        if cleaned != original:
            changed += 1
        for key, n in counts.items():
            total[key] = total.get(key, 0) + n

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    summary = {"rows": len(rows), "changed": changed, "redactions": total}
    print(json.dumps(summary, indent=2))
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        args.log.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
