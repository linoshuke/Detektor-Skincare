"""Focused checks for the v4 dataset layer: BPOM catalog + ingredient overlays."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
from pathlib import Path

from agent.tools.entities import BRANDS
from agent.tools.families import FamilyClassifier
from agent.tools.ingredient_overlays import IngredientOverlays
from agent.tools.ingredients import IngredientClassifier, IngredientKB
from scripts import build_bpom_registry, build_ingredient_overlays, build_knowledge_bases

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_bpom_builder_filters_dedupes_and_is_deterministic(tmp_path: Path):
    raw = tmp_path / "bpom.csv"
    headers = [
        "product_id", "product_register", "product_name", "product_brands",
        "product_package", "product_form", "status", "product_expired",
        "registrar", "manufacturer_name", "ingredients",
    ]
    rows = [
        {
            "product_id": "P1", "product_register": "na11250100043",
            "product_name": "Cream &amp; Serum", "product_brands": "Brand A",
            "product_package": "Botol", "product_form": "Krim", "status": "Berlaku",
            "product_expired": "2028-01-13", "registrar": "PT A",
            "manufacturer_name": "PT A", "ingredients": "aqua",
        },
        {
            "product_id": "P2", "product_register": "NA11250100043",
            "product_name": "Duplicate", "product_brands": "Brand B",
            "product_package": "Dus", "product_form": "Gel", "status": "Berlaku",
            "product_expired": "2028-01-13", "registrar": "PT B",
            "manufacturer_name": "PT B", "ingredients": "",
        },
        {
            "product_id": "P3", "product_register": "NA999",
            "product_name": "  Second   Product ", "product_brands": "Brand C",
            "product_package": "Tube", "product_form": "Lotion", "status": "Berlaku",
            "product_expired": "2029-01-01", "registrar": "PT C",
            "manufacturer_name": "PT C", "ingredients": "",
        },
        {
            "product_id": "P4", "product_register": "ML123",
            "product_name": "Non-NA", "product_brands": "Brand D",
            "product_package": "Dus", "product_form": "Krim", "status": "Berlaku",
            "product_expired": "2029-01-01", "registrar": "PT D",
            "manufacturer_name": "PT D", "ingredients": "",
        },
    ]
    with raw.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    out_a, meta_a = tmp_path / "a.jsonl.gz", tmp_path / "a.meta.json"
    out_b, meta_b = tmp_path / "b.jsonl.gz", tmp_path / "b.meta.json"
    meta1 = build_bpom_registry.build(raw, out_a, meta_a)
    build_bpom_registry.build(raw, out_b, meta_b)

    assert out_a.read_bytes() == out_b.read_bytes()
    meta_a_data, meta_b_data = _json(meta_a), _json(meta_b)
    meta_a_data.pop("outputs")
    meta_b_data.pop("outputs")
    assert meta_a_data == meta_b_data
    assert meta1["rows_raw_na"] == 3
    assert meta1["rows_out"] == 2
    assert meta1["duplicates_dropped"] == 1
    assert meta1["raw_sha256"] == _sha(raw)
    assert "packaging expiry" in " ".join(meta1["limitations"])

    with gzip.open(out_a, "rt", encoding="utf-8") as f:
        parsed = [json.loads(line) for line in f if line.strip()]
    assert [r["register"] for r in parsed] == ["NA11250100043", "NA999"]
    assert parsed[0]["name"] == "Cream & Serum"
    assert parsed[1]["name"] == "Second Product"
    assert all("ingredients" not in r for r in parsed)
    assert all(r["source_url"] == build_bpom_registry.REGISTRY_URL for r in parsed)


def test_overlay_builders_preserve_precedence_and_determinism(tmp_path: Path):
    kb_path = tmp_path / "kb.json"
    kb_path.write_text(
        json.dumps(
            {
                "existing ingredient": {"functions": ["emollient"]},
                "empty ingredient": {"functions": []},
            }
        ),
        encoding="utf-8",
    )
    comedo_path = tmp_path / "comedo.json"
    comedo_path.write_text(
        json.dumps({"ingredients": [{"inci": "known comedo", "aliases": ["known alias"]}]}),
        encoding="utf-8",
    )
    cureskin = tmp_path / "cureskin.csv"
    with cureskin.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "inci_name", "is_active", "fa_trigger", "comedogenic", "fragrance",
                "eu_allergen", "alcohol_type", "pregnancy_caution", "product_count",
            ],
        )
        writer.writeheader()
        writer.writerows(
            [
                {
                    "inci_name": "Known Comedo", "is_active": "1", "fa_trigger": "1",
                    "comedogenic": "4", "fragrance": "0", "eu_allergen": "0",
                    "alcohol_type": "drying", "pregnancy_caution": "1", "product_count": "2",
                },
                {
                    "inci_name": "known alias", "is_active": "0", "fa_trigger": "0",
                    "comedogenic": "3", "fragrance": "0", "eu_allergen": "0",
                    "alcohol_type": "", "pregnancy_caution": "0", "product_count": "1",
                },
                {
                    "inci_name": "new comedo", "is_active": "0", "fa_trigger": "0",
                    "comedogenic": "2", "fragrance": "1", "eu_allergen": "1",
                    "alcohol_type": "", "pregnancy_caution": "0", "product_count": "1",
                },
            ]
        )
    cosfunc = tmp_path / "cosfunc.csv"
    with cosfunc.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["ingredient_name", "clean_label", "parent_label", "domain_label"]
        )
        writer.writeheader()
        writer.writerows(
            [
                {"ingredient_name": "Existing Ingredient", "clean_label": "Humectant", "parent_label": "", "domain_label": "d"},
                {"ingredient_name": "Empty Ingredient", "clean_label": "Solvent - Masking", "parent_label": "", "domain_label": "d"},
                {"ingredient_name": "New Ingredient", "clean_label": "Emollient / Skin Conditioning", "parent_label": "", "domain_label": "d"},
            ]
        )
    eu = tmp_path / "eu.json"
    eu.write_text(
        json.dumps(
            {
                "regulation": "test reg",
                "leaveOnThresholdPct": 0.001,
                "rinseOffThresholdPct": 0.01,
                "allergens": [
                    {
                        "id": "b", "slug": "b", "inciName": "Beta", "groupingLabel": None,
                        "aliases": ["B alias"], "annexIIIRef": "Annex III/2",
                        "casNumbers": [], "ecNumbers": [], "category": "fragrance",
                    },
                    {
                        "id": "a", "slug": "a", "inciName": "Alpha", "groupingLabel": None,
                        "aliases": [], "annexIIIRef": "Annex III/1",
                        "casNumbers": [], "ecNumbers": [], "category": "fragrance",
                    },
                ],
                "essentialOilPresets": [{"id": "p1"}],
            }
        ),
        encoding="utf-8",
    )

    out1, out2 = tmp_path / "out1", tmp_path / "out2"
    meta1 = build_ingredient_overlays.build(
        cureskin, cosfunc, eu, kb_path, comedo_path, out1, tmp_path / "sources1"
    )
    build_ingredient_overlays.build(
        cureskin, cosfunc, eu, kb_path, comedo_path, out2, tmp_path / "sources2"
    )
    for name in (
        "ingredient_flags_cureskin.json",
        "ingredient_functions_cosfunc.json",
        "eu_allergens_2023_1545.json",
    ):
        assert (out1 / name).read_bytes() == (out2 / name).read_bytes()

    flags = _json(out1 / "ingredient_flags_cureskin.json")
    known = flags["by_ingredient"]["known comedo"]
    assert known["comedogenic"] is None
    assert known["flags"] == ["fungal-acne", "pregnancy-caution", "drying-alcohol"]
    assert flags["by_ingredient"]["known alias"]["comedogenic"] is None
    assert flags["by_ingredient"]["new comedo"]["comedogenic"] == 2
    assert flags["by_ingredient"]["new comedo"]["flags"] == ["fragrance", "eu-allergens"]
    assert flags["meta"]["comedogenic_ratings_kept"] == 1
    assert flags["meta"]["comedogenic_overlaps_skipped"] == 2
    assert flags["meta"]["licence"] == "CC-BY-4.0"
    assert flags["meta"]["source_url"].startswith("https://github.com/")

    funcs = _json(out1 / "ingredient_functions_cosfunc.json")
    assert "existing ingredient" not in funcs["by_ingredient"]
    assert funcs["by_ingredient"]["empty ingredient"]["functions"] == ["masking", "solvent"]
    assert funcs["by_ingredient"]["new ingredient"]["functions"] == [
        "emollient", "skin_conditioning"
    ]
    assert funcs["meta"]["skipped_existing_kb_functions"] == 1
    assert funcs["meta"]["licence"] == "Apache-2.0"

    eu_data = _json(out1 / "eu_allergens_2023_1545.json")
    assert [a["inci_name"] for a in eu_data["allergens"]] == ["Alpha", "Beta"]
    assert eu_data["meta"]["count"] == 2
    assert eu_data["meta"]["preset_count"] == 1
    assert eu_data["meta"]["licence"] == "MIT"
    assert meta1["eu_allergens"]["count"] == 2


def test_committed_artifacts_provenance_and_caveats():
    bpom_meta = _json(DATA / "sources/bpom_cosmetics.meta.json")
    assert bpom_meta["rows_out"] == 53430
    assert bpom_meta["duplicates_dropped"] == 10
    assert bpom_meta["licence"].startswith("CC0-1.0")
    assert bpom_meta["outputs"]["data/bpom_cosmetics.jsonl.gz"] == _sha(
        DATA / "bpom_cosmetics.jsonl.gz"
    )
    with gzip.open(DATA / "bpom_cosmetics.jsonl.gz", "rt", encoding="utf-8") as f:
        first = json.loads(next(line for line in f if line.strip()))
    assert "ingredients" not in first
    assert first["source_url"] == "https://cekbpom.pom.go.id/"
    assert "source_url" in bpom_meta["fields"]

    cureskin = _json(DATA / "ingredient_flags_cureskin.json")
    assert cureskin["meta"]["licence"] == "CC-BY-4.0"
    assert cureskin["meta"]["comedogenic_ratings_kept"] == 17
    assert cureskin["meta"]["comedogenic_overlaps_skipped"] == 29
    comedo_names = build_ingredient_overlays._load_comedo_names(DATA / "comedogenic_kb.json")
    assert all(
        key not in comedo_names
        for key, entry in cureskin["by_ingredient"].items()
        if entry.get("comedogenic") is not None
    )

    kb = IngredientKB.load()
    cosfunc = _json(DATA / "ingredient_functions_cosfunc.json")
    assert cosfunc["meta"]["licence"] == "Apache-2.0"
    assert cosfunc["meta"]["stored_overlay_only"] == 2373
    for key, entry in cosfunc["by_ingredient"].items():
        existing = kb.by_name.get(key)
        assert not (existing and existing.get("functions"))
        assert entry["functions"]

    eu = _json(DATA / "eu_allergens_2023_1545.json")
    assert eu["meta"]["count"] == 82
    assert eu["meta"]["preset_count"] == 10
    assert eu["meta"]["licence"] == "MIT"

    brands = _json(DATA / "brand_lexicon.json")
    assert brands["meta"]["curated_brands"] == 59
    assert set(brands["brands"]) == {k for k, v in BRANDS.items() if v}
    assert brands["meta"]["bpom_brands_repeated"] == 6961
    assert brands["meta"]["bpom_brands_total"] == 10427


def test_knowledge_base_build_is_deterministic(tmp_path: Path, monkeypatch):
    targets = {
        "OUT_ALIASES": tmp_path / "aliases.json",
        "OUT_COMEDO": tmp_path / "comedo.json",
        "OUT_FAMILIES": tmp_path / "families.json",
        "OUT_BRANDS": tmp_path / "brands.json",
    }
    for attr, path in targets.items():
        monkeypatch.setattr(build_knowledge_bases, attr, path)
    build_knowledge_bases.main()
    first = {attr: path.read_bytes() for attr, path in targets.items()}
    build_knowledge_bases.main()
    for attr, path in targets.items():
        assert path.read_bytes() == first[attr]

    families = json.loads(targets["OUT_FAMILIES"].read_text(encoding="utf-8"))
    assert families["meta"]["overlay_families"] == ["fungal-acne", "pregnancy-caution"]
    assert families["meta"]["known_ingredients"] == 630
    assert families["meta"]["flagged_ingredients"] == 97


def test_runtime_overlay_fallback_and_source_tags():
    classifier = IngredientClassifier()
    funcs, _conf, source = classifier.predict_functions("panthenol")
    assert source == "kb" and funcs

    for name in ("anhydroxylitol", "hydrogenated rapeseed oil", "isoamyl p-methoxycinnamate"):
        funcs, _conf, source = classifier.predict_functions(name)
        assert source == "overlay" and funcs, name

    comedo = classifier.kb.lookup_comedogenic("almond oil")
    assert comedo and comedo["category"] == "cureskin-overlay"
    assert classifier.kb.lookup_comedogenic("lanolin")["category"] != "cureskin-overlay"

    overlay = FamilyClassifier()
    base = FamilyClassifier(use_overlay=False)
    hit = overlay.classify("almond oil")
    assert "fungal-acne" in hit.families
    assert hit.source in {"overlay", "pattern+overlay", "function+overlay"}
    assert base.classify("almond oil").source == "unknown"

    overlays = IngredientOverlays.load()
    assert len(overlays.eu_allergens) >= 82
    assert overlays.is_eu_allergen("pinus mugo leaf oil")
    assert "eu-allergens" in overlay.classify("pinus mugo leaf oil").families


def test_overlay_loader_logs_corrupt_json(tmp_path: Path, caplog):
    (tmp_path / "ingredient_flags_cureskin.json").write_text("{bad", encoding="utf-8")
    with caplog.at_level("WARNING"):
        overlays = IngredientOverlays.load(tmp_path)
    assert overlays.flags == {}
    assert any("Failed to load ingredient overlay" in rec.getMessage() for rec in caplog.records)


def test_overlay_builder_uses_runtime_normalize_name():
    from agent.tools.ingredients import normalize_name

    assert build_ingredient_overlays.normalize_name is normalize_name
