"""Unit tests for the scoped verdict and candidate-resolution guards."""

from __future__ import annotations

import io

from rich.console import Console

from agent.core import SkincareAgent
from agent.schemas import AgentReport, ExpiryResult, HalalResult, IngredientAnalysis, Product
from agent.tools.expiry import is_expired
from agent.tools.entities import extract_entities
from tests.fakes import FakeHalal, FakeIngredients, FakeOBF


def _agent(**kwargs) -> SkincareAgent:
    return SkincareAgent(
        obf=kwargs.pop("obf", FakeOBF()),
        halal=kwargs.pop("halal", FakeHalal()),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=False,
        **kwargs,
    )


def _product() -> Product:
    return Product(
        barcode="8998866200123",
        name="Wardah UV Shield Aqua Fresh Essence",
        brand="Wardah",
    )


def test_product_only_verdict_is_low_and_scoped():
    agent = _agent()
    report = AgentReport(
        query="cek wardah uv shield",
        intents=["check_product"],
        product=_product(),
    )
    verdict = agent._build_single_verdict(report)
    assert verdict["overall_risk"] == "low"
    assert verdict["requested"] == []
    assert sorted(verdict["not_requested"]) == ["bpom", "expiry", "halal", "ingredients"]
    assert verdict["critical_unknown"] == []


def test_unrequested_unknowns_do_not_drag_risk():
    agent = _agent()
    report = AgentReport(
        query="cek wardah uv shield",
        intents=["check_product"],
        product=_product(),
        halal=HalalResult(status="unknown"),
    )
    verdict = agent._build_single_verdict(report)
    assert verdict["overall_risk"] == "low"


def test_requested_halal_unknown_is_unknown():
    agent = _agent()
    report = AgentReport(
        query="cek halal wardah",
        intents=["check_product", "check_halal"],
        product=_product(),
        halal=HalalResult(status="unknown"),
    )
    verdict = agent._build_single_verdict(report)
    assert verdict["overall_risk"] == "unknown"
    assert verdict["critical_unknown"] == ["halal"]


def test_requested_expired_is_high():
    agent = _agent()
    report = AgentReport(
        query="cek expired wardah",
        intents=["check_product", "check_expiry"],
        product=_product(),
        expiry=ExpiryResult(status="expired"),
    )
    verdict = agent._build_single_verdict(report)
    assert verdict["overall_risk"] == "high"


def test_no_product_is_insufficient_data():
    agent = _agent()
    report = AgentReport(
        query="cek halal wardah",
        intents=["check_product", "check_halal"],
        halal=HalalResult(status="verified"),
    )
    verdict = agent._build_single_verdict(report)
    assert verdict["overall_risk"] == "insufficient_data"


def test_unknown_ingredients_are_not_marked_verified():
    agent = _agent()
    report = AgentReport(
        query="cek kandungan wardah",
        intents=["check_product", "check_ingredients"],
        product=_product(),
        ingredients=[IngredientAnalysis(name="Unknown INCI", source="unknown")],
    )

    verdict = agent._build_single_verdict(report)

    assert verdict["overall_risk"] == "unknown"
    assert verdict["critical_unknown"] == ["ingredients"]
    assert verdict["claims"][-1]["status"] == "insufficient_data"


def test_is_expired_handles_known_and_unknown_dates():
    now = __import__("datetime").datetime(2026, 12, 20)

    assert is_expired("2000-01-01", now) is True
    assert is_expired("2099-12-31", now) is False
    assert is_expired("2026-11", now) is True
    assert is_expired("not-a-date", now) is None


def test_generic_query_does_not_resolve_to_unrelated_product():
    agent = _agent()
    obf = agent.obf
    entities = {"brand": None, "product_name": "serum ajaib premium"}
    report = AgentReport(query="cek serum ajaib premium")
    resolved = agent._resolve_product(
        obf.search("serum ajaib premium"), entities, report.query, report
    )
    assert resolved.product is None
    assert resolved.ambiguous is True
    assert report.hitl is not None and report.hitl.status == "pending"


def test_same_brand_wrong_variant_is_ambiguous():
    agent = _agent()
    entities = {"brand": "wardah", "product_name": "wardah lip cream"}
    report = AgentReport(query="cek wardah lip cream")
    resolved = agent._resolve_product(
        agent.obf.search("wardah lip cream"), entities, report.query, report
    )
    assert resolved.product is None
    assert resolved.ambiguous is True


def test_specific_variant_resolves():
    agent = _agent()
    query = "cek wardah uv shield"
    entities = extract_entities(query)
    report = AgentReport(query=query)
    resolved = agent._resolve_product(
        agent.obf.search(entities["product_name"]), entities, query, report
    )
    assert resolved.product is not None
    assert "Wardah UV Shield" in (resolved.product.name or "")


def test_save_disabled_reports_reason():
    agent = SkincareAgent(
        obf=FakeOBF(),
        halal=FakeHalal(),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=False,
    )
    report = agent.run("cek wardah uv shield", auto_approve=True)
    assert report.data_quality["saved"] is False
    assert report.data_quality["save_blocked_reason"] == "saving_disabled"


def test_non_interactive_does_not_save_without_approval(tmp_path):
    agent = SkincareAgent(
        obf=FakeOBF(),
        halal=FakeHalal(),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=True,
        save_dir=tmp_path,
    )
    report = agent.run("cek wardah uv shield", auto_approve=False)
    assert report.data_quality["saved"] is False
    assert report.data_quality["save_blocked_reason"] == "rejected_by_user"
    assert list(tmp_path.glob("*.json")) == []
