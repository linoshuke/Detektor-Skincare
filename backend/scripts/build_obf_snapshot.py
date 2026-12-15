"""Build a small, committed OBF Indonesia snapshot from a full JSONL dump.

Open Beauty Facts publishes a full dump (~100 MB gzipped). The agent only
needs the Indonesian slice for offline evaluation and retrieval tests, so this
script filters the dump and writes a compact, deterministic snapshot.

Usage
-----
    # from a local dump
    uv run python scripts/build_obf_snapshot.py --input path/to/dump.jsonl.gz

    # or download the public dump first (large, one-off)
    uv run python scripts/build_obf_snapshot.py --download

Outputs
-------
    data/obf_id_snapshot.jsonl         one JSON object per Indonesian product
    data/obf_id_ingredient_corpus.csv  products that actually have ingredients
    data/sources/obf_id_snapshot.meta.json

Licence: Open Beauty Facts is ODbL 1.0 (database) / DbCL 1.0 (contents).
The derived files are offered under ODbL 1.0. See NOTICE.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DUMP_URL = "https://world.openbeautyfacts.org/data/openbeautyfacts-products.jsonl.gz"
COUNTRY = "en:indonesia"
ROOT = Path(__file__).resolve().parents[1]
OUT_JSONL = ROOT / "data/obf_id_snapshot.jsonl"
OUT_CORPUS = ROOT / "data/obf_id_ingredient_corpus.csv"
OUT_META = ROOT / "data/sources/obf_id_snapshot.meta.json"

KEEP_FIELDS = [
    "code",
    "product_name",
    "generic_name",
    "brands",
    "brands_tags",
    "ingredients_text",
    "ingredients_text_en",
    "categories",
    "categories_tags",
    "labels",
    "labels_tags",
    "countries_tags",
    "expiration_date",
    "periods_after_opening",
    "image_ingredients_url",
    "image_url",
    "completeness",
    "last_modified_t",
]

CORPUS_FIELDS = [
    "barcode",
    "product_name",
    "brands",
    "ingredients_text",
    "categories",
    "labels",
    "source_url",
]


def _open(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("rt", encoding="utf-8")


def iter_products(path: Path) -> Iterator[dict[str, Any]]:
    with _open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                doc = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(doc, dict):
                yield doc


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _pick(doc: dict[str, Any]) -> dict[str, Any] | None:
    countries = doc.get("countries_tags") or []
    if COUNTRY not in countries:
        return None
    code = str(doc.get("code") or "").strip()
    name = _clean(doc.get("product_name"))
    if not code or not name:
        # A product with no barcode or no name cannot be resolved by the agent.
        return None
    row: dict[str, Any] = {}
    for key in KEEP_FIELDS:
        value = doc.get(key)
        if isinstance(value, list):
            value = [_clean(v) for v in value if _clean(v)]
        else:
            value = _clean(value)
        if value in (None, "", []):
            continue
        row[key] = value
    if not row.get("ingredients_text"):
        row.pop("ingredients_text", None)
    return row


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(input_path: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    scanned = 0
    for doc in iter_products(input_path):
        scanned += 1
        picked = _pick(doc)
        if picked:
            rows.append(picked)
    rows.sort(key=lambda r: (r.get("code") or "", r.get("product_name") or ""))

    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    with_ingredients = [r for r in rows if r.get("ingredients_text")]
    OUT_CORPUS.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CORPUS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CORPUS_FIELDS)
        writer.writeheader()
        for row in with_ingredients:
            writer.writerow(
                {
                    "barcode": row.get("code", ""),
                    "product_name": row.get("product_name", ""),
                    "brands": row.get("brands", ""),
                    "ingredients_text": row.get("ingredients_text", ""),
                    "categories": row.get("categories", ""),
                    "labels": row.get("labels", ""),
                    "source_url": f"https://world.openbeautyfacts.org/product/{row.get('code', '')}",
                }
            )

    brands: dict[str, int] = {}
    for row in rows:
        for brand in str(row.get("brands") or "").split(","):
            brand = brand.strip().lower()
            if brand:
                brands[brand] = brands.get(brand, 0) + 1

    meta = {
        "source": "Open Beauty Facts",
        "source_url": DUMP_URL,
        "country_filter": COUNTRY,
        "licence": "ODbL-1.0 (database) / DbCL-1.0 (contents)",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "input_file": input_path.name,
        "scanned": scanned,
        "products": len(rows),
        "products_with_ingredients": len(with_ingredients),
        "unique_brands": len(brands),
        "outputs": {
            str(OUT_JSONL.relative_to(ROOT)).replace("\\", "/"): _sha256(OUT_JSONL),
            str(OUT_CORPUS.relative_to(ROOT)).replace("\\", "/"): _sha256(OUT_CORPUS),
        },
    }
    OUT_META.parent.mkdir(parents=True, exist_ok=True)
    OUT_META.write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, help="local .jsonl or .jsonl.gz dump")
    ap.add_argument("--download", action="store_true", help="download the public OBF dump")
    args = ap.parse_args()

    if args.download:
        import httpx

        target = Path.home() / ".cache" / "obf" / "products.jsonl.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            print(f"Downloading {DUMP_URL} -> {target}")
            with httpx.stream("GET", DUMP_URL, timeout=300.0, follow_redirects=True) as r:
                r.raise_for_status()
                with target.open("wb") as f:
                    for chunk in r.iter_bytes(1 << 20):
                        f.write(chunk)
        input_path = target
    elif args.input:
        input_path = args.input
    else:
        ap.error("pass --input PATH or --download")

    meta = build(input_path)
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
