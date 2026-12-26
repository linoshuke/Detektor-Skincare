from __future__ import annotations

import io

from rich.console import Console

from agent.conversation import product_from_report
from agent.core import SkincareAgent
from agent.schemas import Product
from tests.fakes import FakeHalal, FakeIngredients, FakeOBF


def _agent() -> SkincareAgent:
    return SkincareAgent(
        obf=FakeOBF(),
        halal=FakeHalal(),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=False,
    )


def test_follow_up_inherits_product_identity_and_runs_requested_check():
    agent = _agent()
    product = product_from_report(
        {"product": Product(barcode="8998866200123", name="Wardah UV Shield", brand="Wardah").model_dump()}
    )
    assert product is not None

    report = agent.evaluate(
        "halal nggak?", context_product=product, context_check_id="source-check-id"
    )
    assert "check_halal" in report.intents
    assert "clarify" not in report.intents
    assert report.entities["product_identity_source"] == "conversation_context"
    assert report.entities["barcode"] == "8998866200123"
    assert report.inherited_context is not None
    assert report.inherited_context["check_id"] == "source-check-id"
    assert report.inherited_context["product"]["brand"] == "Wardah"
    assert report.evidence


def test_explicit_new_product_does_not_inherit_context():
    agent = _agent()
    old = Product(barcode="8998866200123", name="Wardah UV Shield", brand="Wardah")
    report = agent.evaluate("cek BPOM Emina Bright Stuff", context_product=old, context_check_id="source-id")
    assert "check_bpom" in report.intents
    assert "product_identity_source" not in report.entities
    assert report.inherited_context is None


def test_comparison_report_never_seeds_follow_up():
    assert product_from_report({"comparison": {"sides": []}, "product": {"brand": "Wardah"}}) is None
    assert product_from_report(None) is None


def test_compare_follow_up_asks_which_second_product_explicitly():
    agent = _agent()
    active = Product(
        barcode="8998866200123", name="Wardah UV Shield Aqua Fresh Essence", brand="Wardah"
    )

    for query in ("Bandingkan dengan produk lain", "bandingkan sama produk tadi"):
        report = agent.evaluate(query, context_product=active, context_check_id="source-id")
        assert report.intents == ["compare"]
        assert "compare_butuh_produk_pembanding" in report.missing_data
        assert "Wardah UV Shield" in report.reply
        assert "produk apa" in report.reply
        assert report.entities["compare_base_ref"]["barcode"] == active.barcode


def test_compare_with_one_new_product_uses_active_product_as_first_side():
    agent = _agent()
    active = Product(
        barcode="8998866200123", name="Wardah UV Shield Aqua Fresh Essence", brand="Wardah"
    )

    for query, pending in (
        ("bandingkan sama Azarine sunscreen", False),
        ("Azarine sunscreen", True),
    ):
        report = agent.evaluate(query, context_product=active, pending_compare=pending)
        assert report.intents == ["compare"]
        assert report.comparison is not None
        assert len(report.comparison.sides) == 2
        assert report.comparison.sides[0].product.brand == "Wardah"
        assert report.comparison.sides[1].product.brand == "Azarine"

    unrelated = agent.evaluate(
        "halal nggak?", context_product=active, context_check_id="source-id", pending_compare=False
    )
    assert "check_halal" in unrelated.intents


def test_safety_question_runs_all_checks_and_never_says_safe():
    agent = _agent()
    active = Product(
        barcode="8998866200123", name="Wardah UV Shield Aqua Fresh Essence", brand="Wardah"
    )

    contextual = agent.evaluate(
        "apakah produk ini aman untuk ibu bayi", context_product=active, context_check_id="source-id"
    )
    assert "check_halal" in contextual.intents
    assert "check_bpom" in contextual.intents
    assert "check_expiry" in contextual.intents
    assert "check_ingredients" in contextual.intents
    assert contextual.product is not None
    assert contextual.halal is not None
    assert contextual.bpom is not None
    assert contextual.expiry is not None
    assert "Aman, nih" not in contextual.reply
    assert "bukan jaminan medis" in contextual.reply
    assert "dokter atau bidan" in contextual.reply

    explicit = agent.evaluate("apakah Wardah UV Shield aman untuk ibu menyusui")
    assert "menyusui" not in (explicit.entities.get("product_name") or "").lower()
    assert "check_halal" in explicit.intents and "check_ingredients" in explicit.intents
    assert "Aman, nih" not in explicit.reply

    suffixed = agent.evaluate(
        "apakah produk ini aman untuk anakku", context_product=active, context_check_id="source-id"
    )
    assert {"check_product", "check_halal", "check_bpom", "check_expiry", "check_ingredients"}.issubset(
        suffixed.intents
    )
    assert suffixed.product is not None and suffixed.product.brand == "Wardah"
    assert "anakku" not in (suffixed.entities.get("product_name") or "").lower()
    assert "Aman, nih" not in suffixed.reply
    assert "bukan jaminan medis" in suffixed.reply
