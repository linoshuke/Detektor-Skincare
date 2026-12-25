"""Build the Indonesian BPOM cosmetics catalog from the Kaggle registry CSV.

Input (not committed; download separately):
    data/raw/bpom/bpom_data.csv

Outputs:
    data/bpom_cosmetics.jsonl.gz
    data/sources/bpom_cosmetics.meta.json

Only rows whose ``product_register`` starts with ``NA`` (notifikasi kosmetik)
are kept. The source has no ingredient text for these rows and
``product_expired`` is the BPOM registration validity date, not packaging
expiry or PAO. This script never invents either field.

Licence: Kaggle dataset metadata declares CC0-1.0. The source registry is
https://cekbpom.pom.go.id/; verify the registry's terms before commercial
redistribution. See NOTICE.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import html
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/bpom/bpom_data.csv"
OUT = ROOT / "data/bpom_cosmetics.jsonl.gz"
META = ROOT / "data/sources/bpom_cosmetics.meta.json"

SOURCE = "BPOM Indonesia Product Registry (Kaggle: israhabibi/bpom-indonesia-product-registry)"
SOURCE_URL = "https://www.kaggle.com/datasets/israhabibi/bpom-indonesia-product-registry"
REGISTRY_URL = "https://cekbpom.pom.go.id/"
LICENCE = "CC0-1.0 (Kaggle metadata; verify cekbpom.pom.go.id terms)"
RETRIEVED_AT = "2026-12-25T00:00:00Z"

FIELDS = [
    "register",
    "name",
    "brand",
    "form",
    "package",
    "registrar",
    "manufacturer",
    "status",
    "valid_until",
    "source_product_id",
    "source_url",
]

FIELD_MAP = {
    "register": "product_register",
    "name": "product_name",
    "brand": "product_brands",
    "form": "product_form",
    "package": "product_package",
    "registrar": "registrar",
    "manufacturer": "manufacturer_name",
    "status": "status",
    "valid_until": "product_expired",
    "source_product_id": "product_id",
}

_WS_RE = re.compile(r"\s+")


def _clean(value: Any) -> str:
    text = html.unescape(str(value or ""))
    return _WS_RE.sub(" ", text).strip()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_gzip_jsonl(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw:
        # mtime=0 and empty filename keep the gzip bytes reproducible.
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
            for row in rows:
                line = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                gz.write((line + "\n").encode("utf-8"))


def build(raw: Path = RAW, out: Path = OUT, meta_path: Path = META) -> dict[str, Any]:
    if not raw.exists():
        raise FileNotFoundError(f"Raw BPOM CSV not found: {raw}")

    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    raw_na_rows = 0
    duplicates_dropped = 0
    with raw.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        for src in csv.DictReader(f):
            register = _clean(src.get("product_register")).upper()
            if not register.startswith("NA"):
                continue
            raw_na_rows += 1
            if register in seen:
                duplicates_dropped += 1
                continue
            seen.add(register)
            row = {field: _clean(src.get(src_field)) for field, src_field in FIELD_MAP.items()}
            row["register"] = register
            row["source_url"] = REGISTRY_URL
            rows.append(row)

    rows.sort(key=lambda r: (r["register"], r["source_product_id"]))
    _write_gzip_jsonl(out, rows)

    meta: dict[str, Any] = {
        "source": SOURCE,
        "source_url": SOURCE_URL,
        "source_registry": REGISTRY_URL,
        "row_source_url": REGISTRY_URL,
        "licence": LICENCE,
        "retrieved_at": RETRIEVED_AT,
        "raw_file": str(raw.relative_to(ROOT)).replace("\\", "/") if raw.is_relative_to(ROOT) else str(raw),
        "raw_sha256": _sha256(raw),
        "raw_bytes": raw.stat().st_size,
        "filter": "product_register starts with NA",
        "rows_raw_na": raw_na_rows,
        "rows_out": len(rows),
        "duplicates_dropped": duplicates_dropped,
        "unique_registers": len(seen),
        "fields": FIELDS,
        "outputs": {
            str(out.relative_to(ROOT)).replace("\\", "/") if out.is_relative_to(ROOT) else str(out): _sha256(out)
        },
        "limitations": [
            "Source rows with NA prefix contain no ingredient text; ingredients are never inferred here.",
            "valid_until is the BPOM registration validity date (product_expired), not packaging expiry or PAO.",
            "Duplicate registration numbers in the source are dropped deterministically (first row kept).",
        ],
    }
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path, default=RAW)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--meta", type=Path, default=META)
    args = ap.parse_args()
    meta = build(args.raw, args.out, args.meta)
    print(json.dumps({k: meta[k] for k in ("rows_raw_na", "rows_out", "duplicates_dropped", "outputs")}, indent=2))


if __name__ == "__main__":
    main()
