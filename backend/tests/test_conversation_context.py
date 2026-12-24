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
