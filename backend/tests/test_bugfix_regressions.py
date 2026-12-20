"""Regression tests for the three bugs fixed during the build.

Bug 1: category/marketing words must not identify a product.
Bug 2: compare must never be saved without two distinct resolved products.
Bug 3: halal ``verified`` requires a public record URL at tool and core layer.
"""

from __future__ import annotations

import io

from rich.console import Console

from agent.core import SkincareAgent
from agent.schemas import (
    AgentReport,
    ComparisonReport,
    ComparisonSide,
    Product,
)
from agent.tools.entities import extract_entities
from tests.fakes import FakeHalal, FakeIngredients, FakeOBF


def _agent(**kwargs) -> SkincareAgent:
    return SkincareAgent(
        obf=kwargs.pop("obf", FakeOBF()),
        halal=kwargs.pop("halal", FakeHalal()),
        ingredients=FakeIngredients(),
        console=Console(file=io.StringIO()),
        interactive=False,
        save_reports=kwargs.pop("save_reports", False),
        **kwargs,
    )


def _product(barcode: str = "8998866200123", name: str = "Wardah UV Shield", brand: str = "Wardah") -> Product:
    return Product(barcode=barcode, name=name, brand=brand)


def _halal_evidence(report: AgentReport):
    return [ev for ev in report.evidence if ev.claim == "halal_status"]


# --------------------------------------------------------------------- Bug 1
def test_generic_marketing_query_does_not_resolve_candidate_sharing_only_generic_words():
    agent = _agent()
    candidates = [Product(barcode="1", name="X Serum Premium", brand="X")]
    entities = {"brand": None, "product_name": "serum ajaib premium"}
    report = AgentReport(query="cek serum ajaib premium")

    resolved = agent._resolve_product(candidates, entities, report.query, report)

    assert resolved.product is None
    assert resolved.ambiguous is True
    assert report.hitl is not None and report.hitl.status == "pending"


def test_generic_query_without_identity_tokens_is_ambiguous():
    agent = _agent()
    report = agent.run("cek serum ajaib premium", auto_approve=True)

    assert report.product is None
    assert report.verdict["overall_risk"] == "insufficient_data"
    assert report.data_quality["saved"] is False


def test_brand_query_still_resolves_after_marketing_filter():
    """Anti-overfix guard: brand + category queries keep working (S17-S20)."""
    agent = _agent()
    query = "cek hanasui lip cream"
    entities = extract_entities(query)
    report = AgentReport(query=query)

    resolved = agent._resolve_product(
        agent.obf.search(entities["product_name"]), entities, query, report
    )

    assert resolved.product is not None
    assert "Hanasui Lip Cream" in (resolved.product.name or "")


# --------------------------------------------------------------------- Bug 2
def test_compare_without_two_refs_is_not_saved(tmp_path):
    agent = _agent(save_reports=True, save_dir=tmp_path)
    report = agent.run("bandingkan brand yang bagus", auto_approve=True)

    assert report.data_quality["saved"] is False
    assert "compare_butuh_dua_produk" in report.missing_data
    assert report.comparison is not None
    assert "minimal dua" in (report.comparison.conclusion or "")
    assert list(tmp_path.glob("*.json")) == []


def test_compare_missing_comparison_is_blocked():
    agent = _agent()
    report = AgentReport(query="bandingkan brand yang bagus", intents=["compare"])

    assert agent._can_save(report)[0] is False


def test_compare_one_side_unresolved_is_not_saved(tmp_path):
    agent = _agent(save_reports=True, save_dir=tmp_path)
    report = agent.run(
        "bandingkan wardah uv shield dan serum ajaib premium", auto_approve=True
    )

    assert report.data_quality["saved"] is False
    assert "compare_produk_tidak_lengkap" in report.missing_data
    assert report.comparison is not None
    assert any(side.product is None for side in report.comparison.sides)
    assert list(tmp_path.glob("*.json")) == []


def test_compare_two_identical_products_is_blocked():
    agent = _agent()
    product = _product()
    report = AgentReport(query="bandingkan wardah dan wardah", intents=["compare"])
    report.comparison = ComparisonReport(
        sides=[
            ComparisonSide(label="Produk 1", product=product),
            ComparisonSide(label="Produk 2", product=product),
        ],
        conclusion="dua produk sama",
    )

    assert agent._can_save(report)[0] is False


def test_compare_tracks_evidence_per_side_and_keeps_third_row_value():
    agent = _agent()
    report = agent.run(
        "bandingkan wardah uv shield, azarine hydrasoothe, dan carasun solar smart",
        auto_approve=True,
    )

    comparison = report.comparison
    assert comparison is not None
    assert len(comparison.sides) == 3
    first_ids = set(comparison.sides[0].evidence_ids)
    second_ids = set(comparison.sides[1].evidence_ids)
    assert first_ids
    assert second_ids
    assert first_ids.isdisjoint(second_ids)

    rows = {row.attribute: row for row in comparison.rows}
    assert rows["product"].values == [side.product.name for side in comparison.sides]
    assert rows["product"].left == rows["product"].values[0]
    assert rows["product"].right == rows["product"].values[1]
    assert len(rows["product"].values) == 3

    claims = {claim["claim"]: claim for claim in report.verdict["claims"]}
    assert claims["side_1_product"]["evidence_ids"]
    assert set(claims["side_1_product"]["evidence_ids"]).issubset(first_ids)
    assert set(claims["side_1_product"]["evidence_ids"]).isdisjoint(second_ids)
    assert claims["side_1_ingredients"]["status"] == "verified"


def test_compare_keeps_specific_missing_reason():
    agent = _agent()
    report = AgentReport(query="bandingkan barcode tidak ada", intents=["compare"])
    comparison = agent._run_compare(
        [{"raw": "barcode tidak ada", "barcode": "0000000"}, {"raw": "wardah", "product_name": "wardah"}],
        report,
        {},
        report.query,
    )

    assert comparison.sides[0].missing_data == ["barcode_tidak_ditemukan"]


# --------------------------------------------------------------------- Bug 3
def test_halal_verified_without_url_is_downgraded_in_core():
    agent = _agent(halal=FakeHalal(halal_mode="no_url"))
    report = agent.run("cek halal wardah uv shield", auto_approve=True)

    assert report.halal is not None
    assert report.halal.status == "needs_review"
    assert report.verdict["overall_risk"] == "medium"

    evidence = _halal_evidence(report)
    assert evidence
    assert all(ev.status == "needs_review" for ev in evidence)
    assert all(ev.url is None for ev in evidence)
    assert all(ev.url_kind == "api_endpoint" for ev in evidence)
    assert not any(ev.status == "verified" for ev in evidence)


def test_halal_with_url_and_product_match_stays_verified():
    agent = _agent()
    report = agent.run("cek halal wardah uv shield", auto_approve=True)

    assert report.halal is not None
    assert report.halal.status == "verified"

    evidence = _halal_evidence(report)
    assert any(
        ev.status == "verified" and ev.url_kind == "public_record" for ev in evidence
    )
