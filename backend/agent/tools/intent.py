from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.settings import MODELS_DIR
from agent.tools.entities import (
    _brands_in_text,
    detect_safety_context,
    extract_entities,
    has_specific_product,
)


@dataclass
class IntentResult:
    intents: list[str]
    confidence: float
    scores: dict[str, float]
    source: str


HALAL_CUES = [
    "halal", "sertifikat halal", "sertifikasi halal", "bpjph", "mui", "kehalalan",
    "haram", "babi", "pork", "non-halal", "non halal", "label halal", "logo halal",
]
BPOM_CUES = [
    "bpom", "notifikasi", "izin edar", "registrasi", "resmi masuk", "masuk indonesia",
    "terdaftar", "na18", "na19",
]
EXPIRY_CUES = [
    "expired", "kedaluwarsa", "kadaluarsa", "pao", "exp date", "masa berlaku",
    "masa pakai", "setelah dibuka", "dibuka", "kebuka", "umur simpan", "tahun depan",
    "masih bisa dipakai", "masih boleh dipakai", "masih aman sekarang", "exp",
]

# Strong ingredient cues: the user is explicitly asking about composition or a
# specific risky ingredient. These always count.
INGREDIENT_STRONG = [
    "bahan", "bahannya", "komposisi", "komposisinya", "ingredient", "ingredients",
    "ingredientsnya", "kandungan", "kandungannya", "mengandung", "alkohol",
    "alcohol", "parfum", "fragrance", "pewangi", "paraben", "sulfate", "sulphate",
    "merkuri", "mercury", "sls", "sles", "comedogenic", "non comedogenic",
    "non-comedogenic",
]

# A safety question about a named product is implicitly an ingredient/risk
# question ("skintific moisturizer aman ga buat muka berminyak").
SKIN_CONCERN_CUES = [
    "iritasi", "breakout", "berminyak", "kering", "sensitif", "jerawat",
    "berjerawat", "komedo", "alergi", "gatal",
]

# Ingredient actives are weak cues. "niacinamide" in "expired niacinamide
# serum" is a product descriptor, not a request to analyse ingredients.
INGREDIENT_ACTIVES = [
    "niacinamide", "salicylic", "retinol", "vitamin c", "aha", "bha", "pha",
    "hyaluronic", "ceramide", "peptide", "azelaic", "glycolic", "benzoyl",
    "arbutin", "tranexamic", "centella", "panthenol", "allantoin", "squalane",
    "collagen", "zinc",
]

# A weak active cue only becomes an ingredient intent when the user asks an
# ingredient/safety question.
INGREDIENT_QUESTION_RE = re.compile(
    r"\b(?:aman|bahaya|berbahaya|iritasi|bikin|mengandung|persen|kandungan|"
    r"bahan|bahannya|komposisi|paraben|sulfate|sulphate|sls|sles|merkuri|"
    r"mercury|fragrance|parfum|pewangi|alkohol|alcohol|comedogenic|ada|"
    r"apa\s+itu|apa\s+arti|artinya|definisi)\b",
    re.IGNORECASE,
)
PRODUCT_EXISTENCE_CUES = [
    "ada di database", "di database", "keberadaan", "ada di open beauty",
]
CONCEPT_MARKERS = [
    "apa itu", "apa arti", "artinya", "definisi", "wajib", "mengatur", "berarti",
    "cukup", "cara cek", "cara ngecek", "gimana cara", "bagaimana cara", "dimana",
    "bisa dicek", "apakah mungkin", "kapan", "masa berlaku", "masa pakai",
    "umur simpan",
]
STRONG_CONCEPT_MARKERS = ["apa itu", "apa arti", "artinya", "definisi", "apa bedanya"]
RECOMMENDATION_CUES = ["rekomendasi", "recommended", "recommend", "saran", "bagus buat"]
UNSPECIFIED_PRODUCT_RE = re.compile(
    r"\b(?:produk|barang|skincare)\s+(?:ini|saya|ku|aku)\b"
    r"|\bini\s+(?:produk|barang|skincare|serum|toner|moisturizer|sunscreen)\b"
    r"|\b(?:serum|toner|moisturizer|sunscreen|pelembab|pelembap)\s+ini\b"
    r"|\bini\s+kandungannya\b"
    r"|\b(?:bahan|kandungan|komposisi)\s+\w+\s+ini\b"
    r"|\b(?:di|pada)\s+(?:produk|serum|toner|moisturizer|sunscreen|skincare)\s+ini\b",
    re.IGNORECASE,
)
GENERAL_SAFETY_RE = re.compile(r"\b(?:aman|bagus)\s*(?:gak|ga|gk|g|kah|sih)\b", re.IGNORECASE)
BPOM_CODE_RE = re.compile(r"\bna\s?\d{7,}\b", re.IGNORECASE)
ALL_CHECKS_RE = re.compile(
    r"\b(?:cek|periksa)\s+(?:semua|semuanya)\b|\bsemua(?:nya)?\s+cek\b|"
    r"\baudit\s+lengkap\b",
    re.IGNORECASE,
)
STRONG_COMPARE_RE = re.compile(
    r"\b(?:vs|versus|bandingkan|bandingin|compare|comparein|dibanding|"
    r"dibandingkan|dibandingin)\b",
    re.IGNORECASE,
)
GENERIC_COMPARE_MARK_RE = re.compile(
    r"\b(?:bedanya|beda|mending|pilih\s+mana|mana\s+yang|mana\s+yg)\b",
    re.IGNORECASE,
)

ORDER = [
    "check_product",
    "check_halal",
    "check_bpom",
    "check_expiry",
    "check_ingredients",
    "compare",
    "clarify",
    "unknown",
]


def _cue_re(cue: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(cue)}(?!\w)", re.IGNORECASE)


def _match_cues(text: str, cues: list[str]) -> list[str]:
    return [c for c in cues if _cue_re(c).search(text)]


def _has_any(text: str, cues: list[str]) -> bool:
    return any(_cue_re(c).search(text) for c in cues)


def _token_count(text: str) -> int:
    return len([t for t in re.split(r"\s+", text.strip()) if t])


def _compare_cue(text: str) -> bool:
    if STRONG_COMPARE_RE.search(text):
        return True

    brands = _brands_in_text(text)
    # Two brands joined by a connector with a comparative adjective:
    # "mana bpom dan halal yang lebih jelas: skintific atau somethinc".
    if (
        len(brands) >= 2
        and re.search(r"\b(?:atau|dan|sama|dengan)\b", text)
        and re.search(r"\b(?:lebih|mending|pilih|banding|jelas|bagus|aman)\b", text)
    ):
        return True

    if not GENERIC_COMPARE_MARK_RE.search(text):
        return False
    if len(brands) >= 2:
        return True
    # Ingredient-to-ingredient comparison: "bedanya niacinamide dan vitamin C".
    if len(set(_match_cues(text, INGREDIENT_ACTIVES))) >= 2:
        return True
    return False


def _cue_labels(text: str) -> dict[str, list[str]]:
    t = text.lower()
    cues: dict[str, list[str]] = {}

    def add(label: str, items: list[str]) -> None:
        matched = _match_cues(t, items)
        if matched:
            cues[label] = matched

    add("check_halal", HALAL_CUES)
    add("check_bpom", BPOM_CUES)
    add("check_expiry", EXPIRY_CUES)

    strong_ing = _match_cues(t, INGREDIENT_STRONG)
    actives = _match_cues(t, INGREDIENT_ACTIVES)
    has_other_domain = bool(
        cues.get("check_halal") or cues.get("check_bpom") or cues.get("check_expiry")
    )
    if strong_ing:
        cues["check_ingredients"] = strong_ing
        if actives:
            cues["check_ingredients"].extend(actives)
    elif actives and INGREDIENT_QUESTION_RE.search(t) and not has_other_domain:
        cues["check_ingredients"] = actives
    elif (
        not has_other_domain
        and _match_cues(t, SKIN_CONCERN_CUES)
        and not _compare_cue(t)
        and has_specific_product(text)
    ):
        cues["check_ingredients"] = _match_cues(t, SKIN_CONCERN_CUES)

    if BPOM_CODE_RE.search(text):
        cues.setdefault("check_bpom", []).append("bpom_code")
    if _compare_cue(text):
        cues["compare"] = ["compare_marker"]
    if _has_any(t, PRODUCT_EXISTENCE_CUES):
        cues["product_existence"] = _match_cues(t, PRODUCT_EXISTENCE_CUES)
    if detect_safety_context(text):
        # Safety questions need the full picture: halal, BPOM, expiry, ingredients.
        for label in ("check_halal", "check_bpom", "check_expiry", "check_ingredients"):
            cues.setdefault(label, ["safety_context"])
    return cues


def _ml_scores(pipeline: Any, labels: list[str], text: str) -> dict[str, float]:
    if hasattr(pipeline, "decision_function"):
        raw = pipeline.decision_function([text])
        raw = raw[0] if hasattr(raw[0], "__iter__") else raw
        return {lbl: 1 / (1 + math.exp(-float(s))) for lbl, s in zip(labels, raw)}
    pred = pipeline.predict([text])[0]
    return {lbl: float(v) for lbl, v in zip(labels, pred)}


def _ovr_probabilities(pipeline: Any, labels: list[str], text: str) -> dict[str, float]:
    """Per-label calibrated P(y=1), avoiding OvR's cross-class normalisation."""
    if hasattr(pipeline, "estimators_"):
        out: dict[str, float] = {}
        for lbl, est in zip(labels, pipeline.estimators_):
            proba = est.predict_proba([text])[0]
            out[lbl] = float(proba[1]) if len(proba) > 1 else float(proba[0])
        return out
    if hasattr(pipeline, "predict_proba"):
        proba = pipeline.predict_proba([text])[0]
        return {lbl: float(p) for lbl, p in zip(labels, proba)}
    return {}


def _conflicts(
    label: str,
    cues: dict[str, list[str]],
    text: str,
) -> bool:
    has_ing = "check_ingredients" in cues
    has_halal = "check_halal" in cues
    has_bpom = "check_bpom" in cues
    has_expiry = "check_expiry" in cues
    has_existence = "product_existence" in cues

    if label == "check_ingredients":
        if not has_ing:
            if not INGREDIENT_QUESTION_RE.search(text):
                return True
            if has_halal or has_bpom or has_expiry or has_existence:
                return True
            if GENERAL_SAFETY_RE.search(text):
                return True
    if label == "check_expiry" and not has_expiry:
        if has_halal or has_bpom or has_ing:
            return True
    if label == "check_halal" and not has_halal:
        if has_bpom or has_expiry or has_ing:
            return True
    if label == "check_bpom" and not has_bpom:
        if has_halal or has_expiry or has_ing:
            return True
    if label == "compare" and "compare" not in cues:
        return True
    return False


class IntentClassifier:
    def __init__(self, model_path: str | Path | None = None):
        import joblib

        self.model_path = Path(model_path) if model_path else (MODELS_DIR / "intent_clf.joblib")
        self.pipeline = None
        self.calibrated_pipeline = None
        self.calibration_meta: dict[str, Any] = {}
        self.labels: list[str] = []
        if self.model_path.exists():
            obj = joblib.load(self.model_path)
            self.pipeline = obj["pipeline"]
            self.labels = obj["labels"]
            self.calibrated_pipeline = obj.get("calibrated_pipeline")
            self.calibration_meta = obj.get("calibration") or {}

    def predict_detailed(self, text: str, threshold: float = 0.35) -> IntentResult:
        t = (text or "").strip()
        low = t.lower()
        ents = extract_entities(t)
        specific = has_specific_product(t, ents)
        cues = _cue_labels(t)

        if self.pipeline is None:
            intents = self._rule_based(t)
            return IntentResult(intents=intents, confidence=0.4, scores={}, source="rule_fallback")

        scores = _ml_scores(self.pipeline, self.labels, t)
        picked: set[str] = set(cues.keys())
        picked.discard("product_existence")

        # ML can add labels that the keyword cues missed, but not when an
        # explicit domain cue contradicts them (e.g. an ingredients prediction
        # on a pure BPOM-number query).
        for label, score in scores.items():
            if score < 0.5:
                continue
            if _conflicts(label, cues, low):
                continue
            if label in picked or score >= 0.55:
                picked.add(label)

        # Explicit "cek semuanya" / "audit lengkap" means every available check.
        if ALL_CHECKS_RE.search(low):
            picked |= {
                "check_halal",
                "check_bpom",
                "check_expiry",
                "check_ingredients",
            }

        # A vague one/two-word query with no product and no strong concept
        # marker is a clarification question, even if ML guessed a domain.
        short_vague = _token_count(low) <= 4 and not specific
        has_concept = _has_any(low, CONCEPT_MARKERS)
        strong_concept = _has_any(low, STRONG_CONCEPT_MARKERS)
        references_unspecified = bool(UNSPECIFIED_PRODUCT_RE.search(low))
        recommendation = _has_any(low, RECOMMENDATION_CUES) and not specific

        if "compare" not in picked:
            if short_vague and not strong_concept:
                picked = {"clarify"}
            elif recommendation:
                picked = {"clarify"}
            elif references_unspecified and not specific and not has_concept:
                picked = {"clarify"}

        # A regulatory BPOM concept question ("apakah bpom mengatur klaim non
        # comedogenic") is not an ingredient analysis.
        if "check_bpom" in picked and re.search(
            r"\b(?:mengatur|klaim|diatur|regulasi)\b", low
        ):
            picked.discard("check_ingredients")

        # PAO vs expired-date is an expiry concept, not a product comparison.
        if "compare" in picked and ("pao" in low or "kadaluarsa" in low) and (
            "expired" in low or "kadaluarsa" in low
        ):
            picked.discard("compare")

        # Per LABEL_SPEC 2.3, `compare` stands alone: a comparison query does
        # not also carry single-product check labels.
        if "compare" in picked:
            picked = {"compare"}

        # Add check_product when a product is identified and a domain check was
        # requested, but never for compare or for generic concept questions.
        domain = {
            "check_halal",
            "check_bpom",
            "check_expiry",
            "check_ingredients",
        }
        if specific and ("compare" not in picked) and (picked & domain):
            picked.add("check_product")

        if not picked:
            picked = {"check_product"} if specific else {"clarify"}

        if "check_product" in picked and not specific:
            picked.discard("check_product")
        if not picked:
            picked = {"clarify"}

        # Keep "clarify" exclusive.
        if "clarify" in picked and len(picked) > 1:
            picked.discard("clarify")

        ordered = sorted(picked, key=lambda x: ORDER.index(x) if x in ORDER else 99)
        conf = max(
            (scores.get(p, 0.5) for p in ordered if p in scores),
            default=0.5,
        )
        # Calibrated confidence is reported but never used to pick labels: the
        # selection gates above deliberately stay on the uncalibrated scores so
        # enabling calibration cannot silently change behaviour.
        if self.calibrated_pipeline is not None:
            cal = _ovr_probabilities(self.calibrated_pipeline, self.labels, t)
            cal_vals = [cal[p] for p in ordered if p in cal]
            if cal_vals:
                conf = min(cal_vals)
        return IntentResult(
            intents=ordered,
            confidence=round(float(conf), 3),
            scores={k: round(v, 3) for k, v in scores.items()},
            source="ml+rules",
        )

    def predict(self, text: str, threshold: float = 0.35) -> list[str]:
        return self.predict_detailed(text, threshold=threshold).intents

    def _rule_based(self, text: str) -> list[str]:
        low = text.lower()
        ents = extract_entities(text)
        specific = has_specific_product(text, ents)
        cues = _cue_labels(text)
        picked = {k for k in cues if k != "product_existence"}

        if ALL_CHECKS_RE.search(low):
            picked |= {"check_halal", "check_bpom", "check_expiry", "check_ingredients"}

        short_vague = _token_count(low) <= 4 and not specific
        has_concept = _has_any(low, CONCEPT_MARKERS)
        strong_concept = _has_any(low, STRONG_CONCEPT_MARKERS)
        references_unspecified = bool(UNSPECIFIED_PRODUCT_RE.search(low))
        recommendation = _has_any(low, RECOMMENDATION_CUES) and not specific

        if "compare" not in picked:
            if short_vague and not strong_concept:
                picked = {"clarify"}
            elif recommendation:
                picked = {"clarify"}
            elif references_unspecified and not specific and not has_concept:
                picked = {"clarify"}

        if "check_bpom" in picked and re.search(
            r"\b(?:mengatur|klaim|diatur|regulasi)\b", low
        ):
            picked.discard("check_ingredients")

        if "compare" in picked and ("pao" in low or "kadaluarsa" in low) and (
            "expired" in low or "kadaluarsa" in low
        ):
            picked.discard("compare")

        if "compare" in picked:
            picked = {"compare"}

        domain = {"check_halal", "check_bpom", "check_expiry", "check_ingredients"}
        if specific and "compare" not in picked and (picked & domain):
            picked.add("check_product")

        if not picked:
            picked = {"check_product"} if specific else {"clarify"}
        if "check_product" in picked and not specific:
            picked.discard("check_product")
        if not picked:
            picked = {"clarify"}
        if "clarify" in picked and len(picked) > 1:
            picked.discard("clarify")
        return sorted(picked, key=lambda x: ORDER.index(x) if x in ORDER else 99)
