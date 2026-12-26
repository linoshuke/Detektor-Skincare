from __future__ import annotations

from agent.settings import DATA_DIR, MODELS_DIR
from agent.tools.entities import extract_entities, has_specific_product
from agent.tools.ingredients import IngredientClassifier
from agent.tools.intent import IntentClassifier


def test_extract_barcode():
    e = extract_entities("cek barcode 8997209270032")
    assert e["barcode"] == "8997209270032"
    assert e["needs_clarification"] is False


def test_extract_brand_ms_glow():
    e = extract_entities("ms glow red jelly aman gak sih")
    assert e["brand"] == "ms glow"


def test_clarify_when_vague():
    e = extract_entities("cek")
    assert e["needs_clarification"] is True


def test_fuzzy_brand_suggests_three_word_alias_without_asserting_brand():
    e = extract_entities("cek glad 2 glw serum halal ga")

    assert "brand" not in e
    assert e["brand_suggestion"] == {
        "brand": "glad2glow",
        "alias": "glad 2 glow",
        "matched": "glad 2 glw",
        "ratio": 0.9524,
    }
    assert e["needs_clarification"] is True


def test_fuzzy_brand_keeps_short_brand_and_distant_text_exact_only():
    assert "brand_suggestion" not in extract_entities("cek viva sunscreen")
    assert "brand_suggestion" not in extract_entities("cek glad my gloom serum")


def test_intent_compare():
    c = IntentClassifier()
    assert "compare" in c.predict("bandingkan skintific dan azarine sunscreen")


def test_intent_clarify():
    c = IntentClassifier()
    assert c.predict("cek") == ["clarify"]


def test_safety_words_are_not_product_identity():
    e = extract_entities("apakah produk ini aman untuk ibu bayi")
    assert "product_name" not in e
    assert has_specific_product("apakah produk ini aman untuk ibu bayi", e) is False


def test_safety_question_requests_all_checks():
    c = IntentClassifier()
    intents = c.predict("apakah Wardah UV Shield aman untuk ibu bayi")
    assert {
        "check_product",
        "check_halal",
        "check_bpom",
        "check_expiry",
        "check_ingredients",
    }.issubset(intents)
    assert c.predict("bandingkan Wardah dan Emina") == ["compare"]


def test_safety_suffix_words_are_detected_and_not_product_identity():
    from agent.tools.entities import detect_safety_context

    for text, label in (
        ("apakah Wardah UV Shield aman untuk anakku", "bayi"),
        ("apakah Wardah UV Shield aman untuk bayiku", "bayi"),
        ("aman untuk ibu hamilnya", "hamil"),
        ("boleh gak buat alerginya", "alergi"),
    ):
        assert label in detect_safety_context(text), text
        e = extract_entities(text)
        name = (e.get("product_name") or "").lower()
        assert "anakku" not in name and "bayiku" not in name and "hamilnya" not in name and "alerginya" not in name, text

    c = IntentClassifier()
    intents = c.predict("apakah Wardah UV Shield aman untuk anakku")
    assert {
        "check_product",
        "check_halal",
        "check_bpom",
        "check_expiry",
        "check_ingredients",
    }.issubset(intents)


def test_ingredient_classifier_uses_configured_default_paths():
    classifier = IngredientClassifier()

    assert classifier.model_path == MODELS_DIR / "ingredient_clf.joblib"
    assert classifier.kb.by_name
    assert (DATA_DIR / "ingredients_kb.json").is_file()
