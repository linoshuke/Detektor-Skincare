from __future__ import annotations

from agent.tools.entities import extract_entities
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


def test_intent_compare():
    c = IntentClassifier()
    assert "compare" in c.predict("bandingkan skintific dan azarine sunscreen")


def test_intent_clarify():
    c = IntentClassifier()
    assert c.predict("cek") == ["clarify"]
