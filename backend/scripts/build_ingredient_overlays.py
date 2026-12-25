"""Build committed ingredient overlays from three public sources.

Inputs (not committed; see NOTICE for licences):
    data/raw/cureskin/cureskin.csv
    data/raw/cosfunc/cosfunc.csv
    data/raw/eu_allergens/eu_allergens.json

Outputs:
    data/ingredient_flags_cureskin.json
    data/ingredient_functions_cosfunc.json
    data/eu_allergens_2023_1545.json
    data/sources/{cureskin,cosfunc,eu_allergens}.meta.json

Rules:
- OBF canonical names/functions always win. CosFunc rows are stored only for
  ingredients that have no OBF KB entry or whose OBF entry has no functions.
- CureSkin flags are evidence from a source, not a medical verdict. Comedogenic
  ratings are stored only when the ingredient has no entry in
  ``data/comedogenic_kb.json``; curated KB ratings are never overwritten.
- All outputs are sorted and carry source + licence provenance. Re-running the
  builder produces identical bytes.

Run:
    uv run python scripts/build_ingredient_overlays.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW_CURESKIN = ROOT / "data/raw/cureskin/cureskin.csv"
RAW_COSFUNC = ROOT / "data/raw/cosfunc/cosfunc.csv"
RAW_EU = ROOT / "data/raw/eu_allergens/eu_allergens.json"
KB = ROOT / "data/ingredients_kb.json"
COMEDO_KB = ROOT / "data/comedogenic_kb.json"

OUT_CURESKIN = ROOT / "data/ingredient_flags_cureskin.json"
OUT_COSFUNC = ROOT / "data/ingredient_functions_cosfunc.json"
OUT_EU = ROOT / "data/eu_allergens_2023_1545.json"
SOURCES_DIR = ROOT / "data/sources"

RETRIEVED_AT = "2026-12-25T00:00:00Z"
CURESKIN_URL = "https://github.com/cureskin/indian-skincare-ingredient-flags"
COSFUNC_URL = "https://github.com/mhamdanhontor/CosFunc-HO"
EU_URL = "https://github.com/folkkey/eu-cosmetics-82-allergens-2023-1545"

TOKEN_RE = re.compile(r"[^a-z0-9\s\-]+")


def normalize_name(name: str) -> str:
    """Same normalization as agent.tools.ingredients.normalize_name."""
    name = str(name or "").lower().strip()
    name = name.replace("/", " ")
    name = TOKEN_RE.sub(" ", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip()


def normalize_function(label: str) -> list[str]:
    parts = re.split(r"\s+-\s+|/", str(label or ""))
    out: list[str] = []
    for part in parts:
        slug = re.sub(r"[^a-z0-9]+", "_", part.lower()).strip("_")
        if slug:
            out.append(slug)
    return out


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _load_kb(kb_path: Path) -> dict[str, list[str]]:
    if not kb_path.exists():
        return {}
    raw = json.loads(kb_path.read_text(encoding="utf-8"))
    return {
        normalize_name(name): list(entry.get("functions") or [])
        for name, entry in raw.items()
        if isinstance(entry, dict)
    }

def _load_comedo_names(path: Path) -> set[str]:
    if not path.exists():
        return set()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    names: set[str] = set()
    for row in raw.get("ingredients") or []:
        if not isinstance(row, dict):
            continue
        for value in [row.get("inci")] + list(row.get("aliases") or []):
            key = normalize_name(value or "")
            if key:
                names.add(key)
    return names


def _int(value: Any) -> int | None:
    try:
        text = str(value or "").strip()
        return int(float(text)) if text else None
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def _cureskin_flag_list(entry: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    if entry.get("fa_trigger"):
        flags.append("fungal-acne")
    if entry.get("pregnancy_caution"):
        flags.append("pregnancy-caution")
    if entry.get("alcohol_type") == "drying":
        flags.append("drying-alcohol")
    if entry.get("fragrance"):
        flags.append("fragrance")
    if entry.get("eu_allergen"):
        flags.append("eu-allergens")
    return flags


def build_cureskin(
    raw_path: Path,
    out_path: Path,
    meta_path: Path,
    kb: dict[str, list[str]],
    comedo_names: set[str] | None = None,
) -> dict[str, Any]:
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw CureSkin CSV not found: {raw_path}")
    with raw_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (normalize_name(r.get("inci_name", "")), str(r.get("inci_name") or "")))
    comedo_names = comedo_names or set()

    merged: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = normalize_name(row.get("inci_name", ""))
        if not key:
            continue
        original = str(row.get("inci_name") or "").strip()
        entry = merged.setdefault(
            key,
            {
                "name": original,
                "is_active": False,
                "fa_trigger": False,
                "comedogenic": None,
                "fragrance": False,
                "eu_allergen": False,
                "alcohol_types": set(),
                "pregnancy_caution": False,
                "product_count": 0,
            },
        )
        entry["is_active"] = entry["is_active"] or _bool(row.get("is_active"))
        entry["fa_trigger"] = entry["fa_trigger"] or _bool(row.get("fa_trigger"))
        entry["fragrance"] = entry["fragrance"] or _bool(row.get("fragrance"))
        entry["eu_allergen"] = entry["eu_allergen"] or _bool(row.get("eu_allergen"))
        entry["pregnancy_caution"] = entry["pregnancy_caution"] or _bool(row.get("pregnancy_caution"))
        comedo = _int(row.get("comedogenic"))
        if comedo is not None:
            entry["comedogenic"] = comedo if entry["comedogenic"] is None else max(entry["comedogenic"], comedo)
        alcohol = str(row.get("alcohol_type") or "").strip().lower()
        if alcohol:
            entry["alcohol_types"].add(alcohol)
        entry["product_count"] = max(entry["product_count"], _int(row.get("product_count")) or 0)

    by_ingredient: dict[str, dict[str, Any]] = {}
    for key in sorted(merged):
        entry = merged[key]
        alcohol_type = "drying" if "drying" in entry["alcohol_types"] else ("fatty" if "fatty" in entry["alcohol_types"] else "")
        stored_comedo = entry["comedogenic"] if key not in comedo_names else None
        stored = {
            "name": entry["name"],
            "flags": [],
            "is_active": entry["is_active"],
            "fa_trigger": entry["fa_trigger"],
            "comedogenic": stored_comedo,
            "fragrance": entry["fragrance"],
            "eu_allergen": entry["eu_allergen"],
            "alcohol_type": alcohol_type,
            "pregnancy_caution": entry["pregnancy_caution"],
            "product_count": entry["product_count"],
        }
        stored["flags"] = _cureskin_flag_list(stored)
        by_ingredient[key] = stored

    data = {
        "meta": {
            "source": "CureSkin Indian Skincare Ingredient Flags",
            "source_url": CURESKIN_URL,
            "licence": "CC-BY-4.0",
            "retrieved_at": RETRIEVED_AT,
            "raw_rows": len(rows),
            "unique_ingredients": len(by_ingredient),
            "in_local_kb_direct": sum(1 for key in by_ingredient if key in kb),
            "comedogenic_ratings_kept": sum(
                1 for v in by_ingredient.values() if v.get("comedogenic") is not None
            ),
            "comedogenic_overlaps_skipped": sum(
                1 for k, v in merged.items() if v.get("comedogenic") is not None and k in comedo_names
            ),
            "flags": ["fungal-acne", "pregnancy-caution", "drying-alcohol", "fragrance", "eu-allergens"],
            "note": (
                "Source flags are evidence, not a diagnosis. fa_trigger is aggressive in the source "
                "(1,199/1,448 rows) and must not be presented as medical certainty. Comedogenic "
                "ratings are kept only when the local curated KB has no value."
            ),
        },
        "by_ingredient": by_ingredient,
    }
    _write_json(out_path, data)
    meta = {
        "source": data["meta"]["source"],
        "source_url": CURESKIN_URL,
        "licence": "CC-BY-4.0",
        "retrieved_at": RETRIEVED_AT,
        "raw_file": _rel(raw_path),
        "raw_sha256": _sha256(raw_path),
        "raw_bytes": raw_path.stat().st_size,
        "raw_rows": len(rows),
        "unique_ingredients": len(by_ingredient),
        "comedogenic_ratings_kept": data["meta"]["comedogenic_ratings_kept"],
        "output_file": _rel(out_path),
        "output_sha256": _sha256(out_path),
    }
    _write_json(meta_path, meta)
    return meta


def build_cosfunc(raw_path: Path, out_path: Path, meta_path: Path, kb: dict[str, list[str]]) -> dict[str, Any]:
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw CosFunc CSV not found: {raw_path}")
    with raw_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: (normalize_name(r.get("ingredient_name", "")), str(r.get("ingredient_name") or "")))

    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = normalize_name(row.get("ingredient_name", ""))
        if not key:
            continue
        entry = grouped.setdefault(
            key,
            {"name": str(row.get("ingredient_name") or "").strip(), "functions": set(), "labels": set(), "domains": set()},
        )
        label = str(row.get("clean_label") or row.get("parent_label") or "").strip()
        if label:
            entry["labels"].add(label)
            entry["functions"].update(normalize_function(label))
        domain = str(row.get("domain_label") or "").strip()
        if domain:
            entry["domains"].add(domain)

    by_ingredient: dict[str, dict[str, Any]] = {}
    skipped_existing = 0
    for key in sorted(grouped):
        existing = kb.get(key)
        if existing:
            skipped_existing += 1
            continue
        entry = grouped[key]
        by_ingredient[key] = {
            "name": entry["name"],
            "functions": sorted(f for f in entry["functions"] if f),
            "labels": sorted(entry["labels"]),
            "domains": sorted(entry["domains"]),
        }

    data = {
        "meta": {
            "source": "CosFunc-HO",
            "source_url": COSFUNC_URL,
            "licence": "Apache-2.0",
            "retrieved_at": RETRIEVED_AT,
            "raw_rows": len(rows),
            "raw_unique_ingredients": len(
                {str(r.get("ingredient_name") or "").strip() for r in rows if str(r.get("ingredient_name") or "").strip()}
            ),
            "unique_ingredients": len(grouped),
            "in_local_kb_direct": sum(1 for key in grouped if key in kb),
            "skipped_existing_kb_functions": skipped_existing,
            "stored_overlay_only": len(by_ingredient),
            "note": (
                "Overlay only: rows are kept when the ingredient is absent from the OBF KB or its "
                "OBF entry has no functions. OBF canonical names/functions are never overwritten."
            ),
        },
        "by_ingredient": by_ingredient,
    }
    _write_json(out_path, data)
    meta = {
        "source": data["meta"]["source"],
        "source_url": COSFUNC_URL,
        "licence": "Apache-2.0",
        "retrieved_at": RETRIEVED_AT,
        "raw_file": _rel(raw_path),
        "raw_sha256": _sha256(raw_path),
        "raw_bytes": raw_path.stat().st_size,
        "raw_rows": len(rows),
        "raw_unique_ingredients": data["meta"]["raw_unique_ingredients"],
        "unique_ingredients": len(grouped),
        "output_file": _rel(out_path),
        "output_sha256": _sha256(out_path),
    }
    _write_json(meta_path, meta)
    return meta


def build_eu(raw_path: Path, out_path: Path, meta_path: Path) -> dict[str, Any]:
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw EU allergens JSON not found: {raw_path}")
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    allergens: list[dict[str, Any]] = []
    for a in raw.get("allergens") or []:
        aliases = [str(x).strip() for x in (a.get("aliases") or []) if str(x).strip()]
        allergens.append(
            {
                "id": a.get("id"),
                "slug": a.get("slug"),
                "inci_name": a.get("inciName"),
                "normalized_name": normalize_name(a.get("inciName", "")),
                "grouping_label": a.get("groupingLabel"),
                "aliases": aliases,
                "normalized_aliases": sorted({normalize_name(x) for x in aliases if normalize_name(x)}),
                "annex_iii_ref": a.get("annexIIIRef"),
                "cas_numbers": list(a.get("casNumbers") or []),
                "ec_numbers": list(a.get("ecNumbers") or []),
                "category": a.get("category"),
                "is_original_26": bool(a.get("isOriginal26")),
                "is_grouped_entry": bool(a.get("isGroupedEntry")),
                "grouped_constituents": list(a.get("groupedConstituents") or []),
                "common_essential_oils": list(a.get("commonEssentialOils") or []),
                "threshold_leave_on_pct": a.get("thresholdLeaveOnPct"),
                "threshold_rinse_off_pct": a.get("thresholdRinseOffPct"),
                "summary": a.get("summary"),
                "formulator_tip": a.get("formulatorTip"),
            }
        )
    allergens.sort(key=lambda x: (str(x.get("annex_iii_ref") or ""), str(x.get("normalized_name") or "")))
    presets = sorted(list(raw.get("essentialOilPresets") or []), key=lambda x: str(x.get("id") or ""))

    data = {
        "meta": {
            "source": "EU 82 fragrance allergens dataset (Commission Regulation (EU) 2023/1545)",
            "source_url": EU_URL,
            "licence": "MIT",
            "retrieved_at": RETRIEVED_AT,
            "regulation": raw.get("regulation"),
            "placing_on_market_deadline": raw.get("placingOnMarketDeadline"),
            "making_available_deadline": raw.get("makingAvailableDeadline"),
            "leave_on_threshold_pct": raw.get("leaveOnThresholdPct"),
            "rinse_off_threshold_pct": raw.get("rinseOffThresholdPct"),
            "source_tool": raw.get("sourceTool"),
            "count": len(allergens),
            "preset_count": len(presets),
            "note": (
                "Thresholds are regulatory labelling thresholds under EU 2023/1545. "
                "This is not a claim that an Indonesian product is non-compliant."
            ),
        },
        "allergens": allergens,
        "essential_oil_presets": presets,
    }
    _write_json(out_path, data)
    meta = {
        "source": data["meta"]["source"],
        "source_url": EU_URL,
        "licence": "MIT",
        "retrieved_at": RETRIEVED_AT,
        "raw_file": _rel(raw_path),
        "raw_sha256": _sha256(raw_path),
        "raw_bytes": raw_path.stat().st_size,
        "count": len(allergens),
        "output_file": _rel(out_path),
        "output_sha256": _sha256(out_path),
    }
    _write_json(meta_path, meta)
    return meta


def build(
    cureskin_raw: Path = RAW_CURESKIN,
    cosfunc_raw: Path = RAW_COSFUNC,
    eu_raw: Path = RAW_EU,
    kb_path: Path = KB,
    comedo_path: Path = COMEDO_KB,
    out_dir: Path = ROOT / "data",
    sources_dir: Path = SOURCES_DIR,
) -> dict[str, Any]:
    kb = _load_kb(kb_path)
    comedo_names = _load_comedo_names(comedo_path)
    sources_dir.mkdir(parents=True, exist_ok=True)
    return {
        "cureskin": build_cureskin(
            cureskin_raw,
            out_dir / "ingredient_flags_cureskin.json",
            sources_dir / "cureskin.meta.json",
            kb,
            comedo_names,
        ),
        "cosfunc": build_cosfunc(
            cosfunc_raw, out_dir / "ingredient_functions_cosfunc.json", sources_dir / "cosfunc.meta.json", kb
        ),
        "eu_allergens": build_eu(
            eu_raw, out_dir / "eu_allergens_2023_1545.json", sources_dir / "eu_allergens.meta.json"
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cureskin", type=Path, default=RAW_CURESKIN)
    ap.add_argument("--cosfunc", type=Path, default=RAW_COSFUNC)
    ap.add_argument("--eu", type=Path, default=RAW_EU)
    ap.add_argument("--kb", type=Path, default=KB)
    ap.add_argument("--comedo", type=Path, default=COMEDO_KB)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data")
    ap.add_argument("--sources-dir", type=Path, default=SOURCES_DIR)
    args = ap.parse_args()
    metas = build(
        args.cureskin, args.cosfunc, args.eu, args.kb, args.comedo, args.out_dir, args.sources_dir
    )
    summary = {
        "cureskin_unique": json.loads((Path(args.out_dir) / "ingredient_flags_cureskin.json").read_text(encoding="utf-8"))["meta"]["unique_ingredients"],
        "cosfunc_stored": json.loads((Path(args.out_dir) / "ingredient_functions_cosfunc.json").read_text(encoding="utf-8"))["meta"]["stored_overlay_only"],
        "eu_count": metas["eu_allergens"]["count"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
