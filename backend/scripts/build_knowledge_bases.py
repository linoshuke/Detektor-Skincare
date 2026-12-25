"""Build the committed knowledge bases from the raw source files.

Inputs (already in the repo, see NOTICE for licences)
-----------------------------------------------------
    data/ingredients_kb.json            OBF INCI taxonomy (ODbL)
    data/behoss_ingredients.json        family flags + aliases (CC-BY-4.0)
    data/comedogenic_ingredients.csv    comedogenic ratings (MIT)
    data/inci_synonyms.csv              curated INCI aliases (hand-written)
    data/obf_id_snapshot.jsonl          OBF Indonesia slice (ODbL)
    data/bpom_cosmetics.jsonl.gz         BPOM NA registry (Kaggle CC0 metadata)
    data/ingredient_flags_cureskin.json  CureSkin flag overlay (CC-BY-4.0)
    data/ingredient_functions_cosfunc.json CosFunc overlay (Apache-2.0)
    data/eu_allergens_2023_1545.json      EU 82 allergen list (MIT)

Outputs
-------
    data/ingredient_aliases.json        alias -> canonical, merged + deduped
    data/comedogenic_kb.json            normalized comedogenic ratings
    data/ingredient_families.json       family flags + aliases + known set
    data/brand_lexicon.json             curated brands + OBF/BPOM brand frequencies

Everything is sorted and deterministic. Re-run after updating a source file:

    uv run python scripts/build_knowledge_bases.py
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

KB = ROOT / "data/ingredients_kb.json"
BEHOSS = ROOT / "data/behoss_ingredients.json"
COMEDO_CSV = ROOT / "data/comedogenic_ingredients.csv"
SYNONYMS_CSV = ROOT / "data/inci_synonyms.csv"
OBF_SNAPSHOT = ROOT / "data/obf_id_snapshot.jsonl"
BPOM_REGISTRY = ROOT / "data/bpom_cosmetics.jsonl.gz"
CURESKIN_FLAGS = ROOT / "data/ingredient_flags_cureskin.json"
COSFUNC_FUNCTIONS = ROOT / "data/ingredient_functions_cosfunc.json"
EU_ALLERGENS = ROOT / "data/eu_allergens_2023_1545.json"

# Reproducible build timestamp: generated files must hash identically when the
# same source files are rebuilt. Update only when the data layer changes.
BUILD_TIMESTAMP = "2026-12-25T00:00:00Z"

OUT_ALIASES = ROOT / "data/ingredient_aliases.json"
OUT_COMEDO = ROOT / "data/comedogenic_kb.json"
OUT_FAMILIES = ROOT / "data/ingredient_families.json"
OUT_BRANDS = ROOT / "data/brand_lexicon.json"

TOKEN_RE = re.compile(r"[^a-z0-9\s\-]+")


def norm(name: str) -> str:
    """Must stay byte-for-byte compatible with agent.tools.ingredients.normalize_name."""
    name = str(name or "").lower().strip()
    name = name.replace("/", " ")
    name = TOKEN_RE.sub(" ", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip()


def _now() -> str:
    return BUILD_TIMESTAMP


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_aliases(kb_names: set[str]) -> dict[str, Any]:
    synonyms: dict[str, str] = {}
    sources: Counter[str] = Counter()

    curated = ROOT / "data/inci_synonyms.csv"
    if curated.exists():
        with curated.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                alias, canonical = norm(row.get("alias", "")), norm(row.get("canonical", ""))
                if alias and canonical and alias != canonical:
                    synonyms.setdefault(alias, canonical)
                    sources["inci_synonyms.csv"] += 1

    behoss = load_json(BEHOSS)
    for item in behoss.get("ingredients", []):
        canonical = norm(item.get("inci_name", ""))
        if not canonical:
            continue
        for aka in item.get("also_known_as") or []:
            alias = norm(aka)
            # Never let a short alias shadow a real canonical KB entry.
            if alias and alias != canonical and alias not in kb_names:
                synonyms.setdefault(alias, canonical)
                sources["behoss"] += 1

    with COMEDO_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            canonical = norm(row.get("inci", ""))
            if not canonical:
                continue
            for aka in str(row.get("aliases") or "").split(","):
                alias = norm(aka)
                if alias and alias != canonical and alias not in kb_names:
                    synonyms.setdefault(alias, canonical)
                    sources["comedogenic"] += 1

    # Overlay aliases only bridge spelling variants to an existing OBF canonical.
    # They never introduce a new ingredient or override curated aliases.
    compact_kb: dict[str, list[str]] = {}
    for name in kb_names:
        compact = re.sub(r"[^a-z0-9]", "", name)
        if len(compact) >= 5:
            compact_kb.setdefault(compact, []).append(name)

    def add_alias(alias: str, canonical: str, source: str) -> bool:
        alias, canonical = norm(alias), norm(canonical)
        if not alias or alias == canonical or alias in kb_names or canonical not in kb_names:
            return False
        if alias in synonyms:
            return False
        synonyms[alias] = canonical
        sources[source] += 1
        return True

    def resolve_overlay_name(name: str, source: str) -> str | None:
        key = norm(name)
        if not key:
            return None
        if key in kb_names:
            return key
        if key in synonyms and synonyms[key] in kb_names:
            return synonyms[key]
        compact = re.sub(r"[^a-z0-9]", "", key)
        candidates = compact_kb.get(compact) or []
        if len(candidates) == 1 and re.match(r"^[a-z0-9]", key):
            target = candidates[0]
            add_alias(key, target, source)
            return target
        return None

    for path, source, name_key in (
        (CURESKIN_FLAGS, "cureskin", "name"),
        (COSFUNC_FUNCTIONS, "cosfunc", "name"),
    ):
        if not path.exists():
            continue
        try:
            data = load_json(path)
        except Exception:
            continue
        for key in sorted((data.get("by_ingredient") or {}).keys()):
            entry = data["by_ingredient"][key] or {}
            target = resolve_overlay_name(key, source)
            display = norm(entry.get(name_key) or "")
            if target and display and display != target:
                add_alias(display, target, source)

    if EU_ALLERGENS.exists():
        try:
            eu = load_json(EU_ALLERGENS)
        except Exception:
            eu = {}
        for allergen in eu.get("allergens") or []:
            target = resolve_overlay_name(allergen.get("normalized_name") or allergen.get("inci_name") or "", "eu_allergens")
            if not target:
                continue
            for raw_alias in allergen.get("aliases") or []:
                alias = norm(raw_alias)
                if not alias or alias.startswith("annex") or not re.match(r"^[a-z][a-z0-9\s\-]+$", alias):
                    continue
                add_alias(alias, target, "eu_allergens")

    ordered = {k: synonyms[k] for k in sorted(synonyms)}
    return {
        "meta": {
            "generated_at": _now(),
            "count": len(ordered),
            "sources": dict(sorted(sources.items())),
            "note": "Aliases never override a canonical OBF name; curated entries win conflicts.",
        },
        "aliases": ordered,
    }


def build_comedogenic() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    with COMEDO_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            name = norm(row.get("inci", ""))
            if not name:
                continue
            try:
                rating = float(row.get("comedogenic_rating_0_5", ""))
            except (TypeError, ValueError):
                continue
            aliases = [norm(a) for a in str(row.get("aliases") or "").split(",") if norm(a)]
            rows.append(
                {
                    "inci": name,
                    "rating": rating,
                    "category": (row.get("category") or "").strip(),
                    "aliases": aliases,
                    "note": (row.get("note") or "").strip(),
                }
            )
    rows.sort(key=lambda r: r["inci"])
    return {
        "meta": {
            "generated_at": _now(),
            "count": len(rows),
            "source": "icecream100/comedogenic-ingredients",
            "licence": "MIT",
            "scale": "0-5 (higher = more comedogenic)",
        },
        "ingredients": rows,
    }


def build_families() -> dict[str, Any]:
    data = load_json(BEHOSS)
    by_name: dict[str, dict[str, Any]] = {}
    alias_map: dict[str, str] = {}
    for item in data.get("ingredients", []):
        canonical = norm(item.get("inci_name", ""))
        if not canonical:
            continue
        families = sorted(set(item.get("flags") or []))
        by_name[canonical] = {
            "families": families,
            "key_active": item.get("key_active"),
            "source": "behoss",
        }
        for aka in item.get("also_known_as") or []:
            alias = norm(aka)
            if alias and alias != canonical:
                alias_map.setdefault(alias, canonical)

    families = [
        {
            "id": f.get("id"),
            "label": f.get("label"),
            "free_from_label": f.get("free_from_label"),
            "what": f.get("what"),
            "why_it_matters": f.get("why_it_matters"),
        }
        for f in data.get("families", [])
    ]
    existing_ids = {f["id"] for f in families}
    overlay_families = [
        {
            "id": "fungal-acne",
            "label": "Fungal acne triggers (source flag)",
            "free_from_label": "No fungal-acne trigger flag",
            "what": "Ingredients flagged by CureSkin as Malassezia/fungal-acne triggers.",
            "why_it_matters": (
                "Source flag only, not a diagnosis; discuss with a clinician instead of "
                "treating it as medical certainty."
            ),
            "source": "cureskin-overlay",
        },
        {
            "id": "pregnancy-caution",
            "label": "Pregnancy caution (source flag)",
            "free_from_label": "No pregnancy caution flag",
            "what": "Ingredients flagged by CureSkin with a pregnancy caution note.",
            "why_it_matters": (
                "Source flag only, not medical advice; consult a clinician for pregnancy use."
            ),
            "source": "cureskin-overlay",
        },
    ]
    families.extend(f for f in overlay_families if f["id"] not in existing_ids)
    return {
        "meta": {
            "generated_at": _now(),
            "source": data.get("name"),
            "source_url": data.get("url"),
            "updated": data.get("updated"),
            "licence": data.get("licence"),
            "repo_licence": "MIT",
            "known_ingredients": len(by_name),
            "flagged_ingredients": sum(1 for v in by_name.values() if v["families"]),
            "overlay_families": [f["id"] for f in overlay_families if f["id"] not in existing_ids],
            "note": (
                "Family labels are sparse (98 positives across 12 behoss families), so the "
                "runtime family layer is deterministic KB + alias + INCI-pattern + overlay "
                "flags with abstention, not a supervised multi-label model. Overlay families "
                "are source-tagged evidence, not medical verdicts."
            ),
        },
        "families": families,
        "by_ingredient": {k: by_name[k] for k in sorted(by_name)},
        "aliases": {k: alias_map[k] for k in sorted(alias_map)},
    }


def build_brands() -> dict[str, Any]:
    from agent.tools.entities import BRANDS  # noqa: PLC0415 - keep script importable

    brands = {
        canon: {"aliases": sorted(set(aliases)), "source": "curated"}
        for canon, aliases in sorted(BRANDS.items())
        if aliases
    }

    counts: Counter[str] = Counter()
    if OBF_SNAPSHOT.exists():
        with OBF_SNAPSHOT.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                for brand in str(row.get("brands") or "").split(","):
                    brand = norm(brand)
                    if len(brand) >= 3:
                        counts[brand] += 1
    extra = {k: v for k, v in sorted(counts.items()) if v >= 2 and k not in brands}

    bpom_counts: Counter[str] = Counter()
    if BPOM_REGISTRY.exists():
        try:
            with gzip.open(BPOM_REGISTRY, "rt", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    brand = norm(row.get("brand") or "")
                    if len(brand) >= 3:
                        bpom_counts[brand] += 1
        except Exception:
            bpom_counts = Counter()
    bpom_extra = {k: v for k, v in sorted(bpom_counts.items()) if v >= 2}
    return {
        "meta": {
            "generated_at": _now(),
            "curated_brands": len(brands),
            "obf_brands_total": len(counts),
            "obf_brands_repeated": len(extra),
            "bpom_brands_total": len(bpom_counts),
            "bpom_brands_repeated": len(bpom_extra),
            "note": (
                "Curated aliases drive exact matching. OBF/BPOM brand strings are kept "
                "as counts only; fuzzy matching uses them with a high cutoff and never "
                "overrides an exact alias."
            ),
        },
        "brands": brands,
        "obf_brands": extra,
        "bpom_brands": bpom_extra,
    }


def main() -> None:
    kb = load_json(KB) if KB.exists() else {}
    kb_names = {norm(k) for k in kb}

    aliases = build_aliases(kb_names)
    OUT_ALIASES.write_text(json.dumps(aliases, indent=2, ensure_ascii=False), encoding="utf-8")

    comedo = build_comedogenic()
    OUT_COMEDO.write_text(json.dumps(comedo, indent=2, ensure_ascii=False), encoding="utf-8")

    families = build_families()
    OUT_FAMILIES.write_text(json.dumps(families, indent=2, ensure_ascii=False), encoding="utf-8")

    brands = build_brands()
    OUT_BRANDS.write_text(json.dumps(brands, indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "aliases": aliases["meta"]["count"],
        "comedogenic": comedo["meta"]["count"],
        "family_known": families["meta"]["known_ingredients"],
        "family_flagged": families["meta"]["flagged_ingredients"],
        "curated_brands": brands["meta"]["curated_brands"],
        "obf_brands_repeated": brands["meta"]["obf_brands_repeated"],
        "bpom_brands_repeated": brands["meta"]["bpom_brands_repeated"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
