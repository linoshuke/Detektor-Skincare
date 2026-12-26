from __future__ import annotations

from agent.llm.client import LlmResult
from agent.narrative import (
    build_follow_ups,
    build_template_reply,
    compose_narrative,
    narrative_fields,
)
from agent.schemas import AgentReport, HitlCandidate, HitlEvent, Product


def _report(**overrides) -> AgentReport:
    base = dict(
        query="cek wardah",
        intents=["check_halal"],
        product=Product(barcode="111", name="Wardah UV Shield", brand="Wardah"),
        verdict={
            "overall_risk": "low",
            "halal": "verified",
            "bpom": "verified",
            "expiry": "ok",
            "reasons": [],
            "confidence": "high",
            "requested": ["halal", "bpom", "expiry", "ingredients"],
            "not_requested": [],
        },
        ingredients=[],
    )
    base.update(overrides)
    return AgentReport(**base)


class FakeClient:
    def __init__(self, result: LlmResult):
        self.result = result
        self.calls: list[dict] = []

    def generate(self, prompt, **kwargs):
        self.calls.append({"prompt": prompt, **kwargs})
        return self.result


def test_template_reply_for_each_verdict_case():
    assert "Aman" in build_template_reply(_report())
    assert "perhatikan" in build_template_reply(
        _report(verdict={"overall_risk": "medium", "reasons": ["status BPOM perlu review"]})
    )
    assert "Hati-hati" in build_template_reply(
        _report(verdict={"overall_risk": "high", "reasons": ["produk terindikasi expired"]})
    )
    assert "belum bisa" in build_template_reply(
        _report(verdict={"overall_risk": "insufficient_data"})
    ).lower()
    hitl = _report(
        hitl=HitlEvent(
            status="pending",
            candidates=[HitlCandidate(index=1, name="Wardah A"), HitlCandidate(index=2, name="Wardah B")],
        )
    )
    assert "Wardah A" in build_template_reply(hitl)
    clarify = _report(
        missing_data=["klarifikasi_diperlukan"],
        clarifications=["Produk yang mana?"],
    )
    assert build_template_reply(clarify) == "Produk yang mana?"
    compare = _report(
        comparison={"conclusion": "Wardah lebih lengkap datanya.", "sides": [], "rows": [], "confidence": "medium"}
    )
    assert "Wardah lebih lengkap datanya." in build_template_reply(compare)
    compare_pending = _report(
        missing_data=["compare_butuh_produk_pembanding"],
        clarifications=["Mau bandingkan Wardah dengan produk apa?"],
        comparison={"conclusion": "Mau bandingkan Wardah dengan produk apa?", "sides": [], "rows": [], "confidence": "low"},
    )
    assert build_template_reply(compare_pending) == "Mau bandingkan Wardah dengan produk apa?"


def test_follow_ups_are_contextual_and_limited():
    report = _report(
        verdict={
            "overall_risk": "low",
            "halal": "verified",
            "bpom": "verified",
            "expiry": "ok",
            "reasons": [],
            "requested": ["halal"],
            "not_requested": ["bpom", "expiry", "ingredients"],
        }
    )
    chips = build_follow_ups(report)
    assert chips == ["Cek BPOM", "Cek kandungan", "Cek tanggal expired"]
    assert build_follow_ups(_report(hitl=HitlEvent(status="pending"))) == []
    assert build_follow_ups(_report(product=None, verdict={"overall_risk": "insufficient_data"})) == []


def test_compose_narrative_uses_llm_when_valid():
    client = FakeClient(LlmResult(ok=True, status="ok", text="Halo! Wardah UV Shield aman dari data yang aku cek."))
    report = compose_narrative(_report(), client=client)
    assert report.reply == "Halo! Wardah UV Shield aman dari data yang aku cek."
    assert report.reply_source == "llm"
    assert report.follow_ups
    assert client.calls[0]["kind"] == "narrative"
    assert client.calls[0]["system"]
    assert "Wardah UV Shield" in client.calls[0]["prompt"]


def test_compose_narrative_falls_back_on_error_or_forbidden_text():
    failed = FakeClient(LlmResult(ok=False, status="quota_blocked", error="rpd_exceeded"))
    report = compose_narrative(_report(), client=failed)
    assert report.reply_source == "template"
    assert report.reply == build_template_reply(_report())

    unsafe = FakeClient(LlmResult(ok=True, status="ok", text="Dijamin menyembuhkan jerawat! 100% aman!"))
    report = compose_narrative(_report(), client=unsafe)
    assert report.reply_source == "template"
    assert "dijamin" not in report.reply.lower()


def test_compose_narrative_skips_llm_when_config_disabled(monkeypatch):
    monkeypatch.delenv("GEMINI_ENABLED", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    report = compose_narrative(_report())
    assert report.reply_source == "template"
    assert report.reply == build_template_reply(_report())


def test_narrative_fields_computes_legacy_fallback():
    reply, chips = narrative_fields({"verdict": {"overall_risk": "low"}, "product": {"name": "Wardah"}})
    assert "Aman" in reply
    assert isinstance(chips, list)
    assert narrative_fields(None) == ("", [])


def test_safety_template_and_llm_guard():
    safe_question = _report(
        query="apakah Wardah UV Shield aman untuk ibu bayi",
        entities={"safety_context": ["bayi"]},
    )
    reply = build_template_reply(safe_question)
    assert "Aman, nih" not in reply
    assert "bayi/anak" in reply
    assert "bukan jaminan medis" in reply
    assert "dokter atau bidan" in reply

    rejected = FakeClient(
        LlmResult(ok=True, status="ok", text="Aman untuk ibu hamil, tinggal pakai saja.")
    )
    report = compose_narrative(safe_question, client=rejected)
    assert report.reply_source == "template"
    assert "safety_context" in rejected.calls[0]["prompt"]

    accepted = FakeClient(
        LlmResult(
            ok=True,
            status="ok",
            text="Dari data yang dicek belum ada masalah, tapi ini bukan jaminan medis untuk bayi; konsultasi ke dokter atau bidan dulu.",
        )
    )
    report = compose_narrative(safe_question, client=accepted)
    assert report.reply_source == "llm"


def test_safety_guard_rejects_claim_with_negation_in_other_clause():
    safe_question = _report(
        query="apakah Wardah UV Shield aman untuk ibu bayi",
        entities={"safety_context": ["bayi"]},
    )
    for text in (
        "Konsultasikan ke dokter. Aman untuk ibu hamil. Tidak ada masalah.",
        "Bukan jaminan medis, tapi produk ini aman untuk ibu hamil.",
        "Tidak perlu khawatir, produk ini aman untuk ibu hamil. Konsultasi ke dokter bila perlu.",
    ):
        client = FakeClient(LlmResult(ok=True, status="ok", text=text))
        report = compose_narrative(safe_question, client=client)
        assert report.reply_source == "template", text

    qualified = FakeClient(
        LlmResult(
            ok=True,
            status="ok",
            text="Konsultasi ke dokter ya. Produk ini belum tentu aman untuk ibu hamil.",
        )
    )
    report = compose_narrative(safe_question, client=qualified)
    assert report.reply_source == "llm"


def test_safety_template_adds_note_to_comparison():
    compare = _report(
        query="bandingkan Wardah vs Azarine untuk ibu hamil",
        entities={"safety_context": ["hamil"]},
        intents=["compare"],
        comparison={"conclusion": "Wardah lebih lengkap datanya.", "sides": [], "rows": [], "confidence": "medium"},
    )
    reply = build_template_reply(compare)
    assert "Hasil bandingnya: Wardah lebih lengkap datanya." in reply
    assert "bukan jaminan medis" in reply
    assert "dokter atau bidan" in reply

    allergy = _report(
        query="apakah aman untuk kulit sensitif",
        entities={"safety_context": ["alergi"]},
    )
    assert "konsultasikan ke dokter." in build_template_reply(allergy)
