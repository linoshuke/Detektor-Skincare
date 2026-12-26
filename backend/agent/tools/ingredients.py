from __future__ import annotations

import csv
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from joblib import load

from agent.schemas import IngredientAnalysis
from agent.settings import DATA_DIR, MODELS_DIR

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[^a-z0-9\s\-]+")
PERCENT_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*%")
PAREN_RE = re.compile(r"\([^)]*\)")
SPLIT_RE = re.compile(r"[,;•·|\n\r]+")
AND_RE = re.compile(r"\b(?:and|plus|serta)\b|&")

# Common INCI synonyms. The file data/inci_synonyms.csv can extend this map.
DEFAULT_SYNONYMS = {
    "water": "aqua",
    "aqua water": "aqua",
    "eau": "aqua",
    "fragrance": "parfum",
    "perfume": "parfum",
    "aroma": "parfum",
    "vitamin e": "tocopherol",
    "vitamin c": "ascorbic acid",
    "sls": "sodium lauryl sulfate",
    "sles": "sodium laureth sulfate",
    "alcohol denat": "alcohol denat",
    "denatured alcohol": "alcohol denat",
    "ci 77891": "titanium dioxide",
    "ci 77491": "iron oxides",
    "ci 77492": "iron oxides",
    "ci 77499": "iron oxides",
}


def normalize_name(name: str) -> str:
    name = str(name or "").lower().strip()
    name = name.replace("/", " ")
    name = TOKEN_RE.sub(" ", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip()


def _canonical(name: str, synonyms: dict[str, str]) -> str:
    n = normalize_name(name)
    return synonyms.get(n, n)


@dataclass
class IngredientKB:
    by_name: dict[str, dict[str, Any]]
    comedogenic: dict[str, dict[str, Any]]
    synonyms: dict[str, str] = field(default_factory=dict)
    lexicon: set[str] = field(default_factory=set)
    overlays: Any = None

    @classmethod
    def load(
        cls,
        path: str | Path | None = None,
        comedogenic_csv: str | Path | None = None,
        synonyms_csv: str | Path | None = None,
        aliases_json: str | Path | None = None,
        comedogenic_json: str | Path | None = None,
    ) -> "IngredientKB":
        path = DATA_DIR / "ingredients_kb.json" if path is None else path
        comedogenic_csv = DATA_DIR / "comedogenic_ingredients.csv" if comedogenic_csv is None else comedogenic_csv
        synonyms_csv = DATA_DIR / "inci_synonyms.csv" if synonyms_csv is None else synonyms_csv
        aliases_json = DATA_DIR / "ingredient_aliases.json" if aliases_json is None else aliases_json
        comedogenic_json = DATA_DIR / "comedogenic_kb.json" if comedogenic_json is None else comedogenic_json
        p = Path(path)
        by_name = {}
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            by_name = {normalize_name(k): v for k, v in data.items()}

        synonyms = {normalize_name(k): normalize_name(v) for k, v in DEFAULT_SYNONYMS.items()}

        # Merged alias file: curated synonyms + behoss/comedogenic aliases. The
        # CSV still loads afterwards and wins conflicts, so curated behaviour is
        # unchanged when the built file is absent or stale.
        ap = Path(aliases_json)
        if ap.exists():
            try:
                alias_data = json.loads(ap.read_text(encoding="utf-8"))
                for alias, canonical in (alias_data.get("aliases") or {}).items():
                    alias = normalize_name(alias)
                    canonical = normalize_name(canonical)
                    if alias and canonical and alias != canonical:
                        synonyms.setdefault(alias, canonical)
            except Exception:
                logger.warning("Failed to load ingredient aliases %s", ap, exc_info=True)

        sp = Path(synonyms_csv)
        if sp.exists():
            try:
                with sp.open(encoding="utf-8-sig", newline="") as f:
                    for row in csv.DictReader(f):
                        alias = normalize_name(row.get("alias") or "")
                        canonical = normalize_name(row.get("canonical") or "")
                        if alias and canonical:
                            synonyms[alias] = canonical
            except Exception:
                logger.warning("Failed to load ingredient synonyms %s", sp, exc_info=True)

        comedo = {}
        jp = Path(comedogenic_json)
        if jp.exists():
            try:
                jdata = json.loads(jp.read_text(encoding="utf-8"))
                for row in jdata.get("ingredients") or []:
                    name = normalize_name(row.get("inci") or "")
                    if not name:
                        continue
                    entry = {
                        "rating": row.get("rating"),
                        "category": row.get("category"),
                        "note": row.get("note"),
                        "aliases": row.get("aliases"),
                    }
                    comedo[name] = entry
                    for a in row.get("aliases") or []:
                        a = normalize_name(a)
                        if a:
                            comedo.setdefault(a, entry)
            except Exception:
                logger.warning("Failed to load comedogenic KB %s", jp, exc_info=True)
                comedo = {}

        if not comedo:
            cp = Path(comedogenic_csv)
            if cp.exists():
                try:
                    import pandas as pd

                    df = pd.read_csv(cp)
                    for _, row in df.iterrows():
                        name = normalize_name(str(row.get("inci", "")))
                        if not name:
                            continue
                        entry = {
                            "rating": row.get("comedogenic_rating_0_5"),
                            "category": row.get("category"),
                            "note": row.get("note"),
                            "aliases": row.get("aliases"),
                        }
                        comedo[name] = entry
                        aliases = str(row.get("aliases") or "")
                        for a in aliases.split(","):
                            a = normalize_name(a)
                            if a:
                                comedo.setdefault(a, entry)
                except Exception:
                    logger.warning("Failed to load comedogenic CSV %s", cp, exc_info=True)
                    comedo = {}

        lexicon = set(by_name) | set(comedo) | set(synonyms)
        try:
            from agent.tools.ingredient_overlays import IngredientOverlays

            overlays = IngredientOverlays.load()
        except Exception:
            logger.warning("Failed to load ingredient overlays", exc_info=True)
            overlays = None
        return cls(
            by_name=by_name,
            comedogenic=comedo,
            synonyms=synonyms,
            lexicon=lexicon,
            overlays=overlays,
        )

    def lookup(self, name: str) -> dict[str, Any] | None:
        raw = normalize_name(name)
        if raw in self.by_name:
            return self.by_name[raw]
        n = _canonical(name, self.synonyms)
        return self.by_name.get(n)

    def lookup_comedogenic(self, name: str) -> dict[str, Any] | None:
        raw = normalize_name(name)
        entry = self.comedogenic.get(raw)
        if entry is None:
            n = _canonical(name, self.synonyms)
            entry = self.comedogenic.get(n)
        if entry is not None:
            return entry
        if self.overlays is not None:
            rating = self.overlays.comedogenic_for(raw)
            if rating is not None:
                return {
                    "rating": rating,
                    "category": "cureskin-overlay",
                    "note": "Source rating from CureSkin overlay; local curated KB has no entry.",
                }
        return None

    def segment(self, text: str, max_words: int = 6) -> list[str]:
        """Greedy longest-match segmentation using the INCI lexicon.

        Some OBF ingredient strings omit commas. This keeps
        ``tocopherol hydroxyacetophenone`` from becoming one fake ingredient.
        """
        tokens = normalize_name(text).split()
        if not tokens:
            return []
        out: list[str] = []
        i = 0
        while i < len(tokens):
            matched = False
            for j in range(min(max_words, len(tokens) - i), 0, -1):
                cand = " ".join(tokens[i : i + j])
                if cand in self.lexicon or cand in self.synonyms:
                    out.append(cand)
                    i += j
                    matched = True
                    break
            if not matched:
                out.append(tokens[i])
                i += 1
        return out


class IngredientClassifier:
    def __init__(
        self,
        model_path: str | Path | None = None,
        kb_path: str | Path | None = None,
        min_model_confidence: float = 0.25,
    ):
        self.model_path = MODELS_DIR / "ingredient_clf.joblib" if model_path is None else Path(model_path)
        kb_path = DATA_DIR / "ingredients_kb.json" if kb_path is None else kb_path
        self.kb = IngredientKB.load(kb_path)
        self.pipeline = None
        self.labels: list[str] = []
        self.min_model_confidence = min_model_confidence
        if self.model_path.exists():
            obj = load(self.model_path)
            self.pipeline = obj["pipeline"]
            self.labels = obj["labels"]

        # Imported lazily: families imports IngredientKB from this module.
        from agent.tools.families import FamilyClassifier

        self.families = FamilyClassifier(kb=self.kb)

    def split_ingredients(self, ingredients_text: str) -> list[str]:
        text = str(ingredients_text or "").lower()
        text = re.sub(r"^\s*(ingredients?|komposisi|bahan)\s*[:\-]\s*", "", text)
        text = text.replace("may contain", ",").replace("contains", ",")
        text = PERCENT_RE.sub(" ", text)
        text = text.replace("+", ",")
        raw_parts = SPLIT_RE.split(text)
        out: list[str] = []
        for part in raw_parts:
            part = PAREN_RE.sub(" ", part)
            for sub in AND_RE.split(part):
                sub = normalize_name(sub)
                if len(sub) < 2:
                    continue
                if sub in self.kb.by_name or sub in self.kb.synonyms:
                    out.append(sub)
                else:  # keep original sub; canonicalisation happens below
                    # OBF sometimes drops commas. Split a multi-word string only
                    # when segmentation finds at least two known ingredients.
                    if len(sub.split()) >= 2:
                        pieces = self.kb.segment(sub)
                        known_words = sum(
                            len(p.split())
                            for p in pieces
                            if p in self.kb.lexicon or p in self.kb.synonyms
                        )
                        if len(pieces) > 1 and known_words >= 2:
                            out.extend(pieces)
                        else:
                            out.append(sub)
                    else:
                        out.append(sub)
        seen: set[str] = set()
        uniq: list[str] = []
        for name in out:
            raw = normalize_name(name)
            name = raw if raw in self.kb.by_name else _canonical(name, self.kb.synonyms)
            if name and name not in seen and len(name) >= 2:
                seen.add(name)
                uniq.append(name)
        return uniq[:100]

    def predict_functions(self, name: str, top_k: int = 3) -> tuple[list[str], float, str]:
        kb = self.kb.lookup(name)
        if kb and kb.get("functions"):
            return kb["functions"][:top_k], 0.99, "kb"

        if self.kb.overlays is not None:
            overlay_funcs = self.kb.overlays.functions_for(name)
            if overlay_funcs:
                return overlay_funcs[:top_k], 0.85, "overlay"

        if self.pipeline is None or not self.labels:
            return [], 0.0, "unknown"

        if hasattr(self.pipeline, "predict_proba"):
            probs = self.pipeline.predict_proba([name])[0]
        else:
            scores = self.pipeline.decision_function([name])[0]
            smin, smax = float(min(scores)), float(max(scores))
            probs = [(s - smin) / (smax - smin + 1e-9) for s in scores]

        pairs = list(zip(self.labels, probs))
        pairs.sort(key=lambda x: x[1], reverse=True)
        top_label, top_score = pairs[0]
        if float(top_score) < self.min_model_confidence:
            return [], float(top_score), "unknown"
        picked = [(lbl, float(score)) for lbl, score in pairs[:top_k] if score >= self.min_model_confidence]
        source = "model" if float(top_score) >= 0.5 else "model_low_confidence"
        return [lbl for lbl, _ in picked], float(top_score), source

    def analyze(self, ingredients_text: str) -> list[IngredientAnalysis]:
        names = self.split_ingredients(ingredients_text)
        results: list[IngredientAnalysis] = []
        for name in names:
            funcs, conf, source = self.predict_functions(name)
            # Only KB functions are vetted enough to drive risk flags. The char
            # n-gram model is overconfident on OOV names, so its output is shown
            # as a weak hint but never becomes a fragrance/perfuming flag.
            flag_funcs = funcs if source == "kb" else []
            flags = self._flags_for(name, flag_funcs)
            comedo = self.kb.lookup_comedogenic(name)
            if comedo:
                try:
                    rating = float(comedo.get("rating"))
                except Exception:
                    rating = None
                if rating is not None and rating >= 3:
                    flags.append(f"comedogenic_{int(rating) if rating.is_integer() else rating}/5")
            flags = list(dict.fromkeys(flags))
            if comedo and source != "unknown":
                source = f"{source}+comedogenic"
            elif comedo:
                source = "comedogenic_db"
            fam = self.families.classify(name)
            results.append(
                IngredientAnalysis(
                    name=name,
                    functions=funcs,
                    confidence=round(conf, 3),
                    flags=flags,
                    source=source,
                    families=fam.families,
                    family_source=fam.source,
                )
            )
        return results

    def _flags_for(self, name: str, functions: list[str]) -> list[str]:
        flags = []
        n = name.lower()
        if "fragrance" in n or "parfum" in n or "perfuming" in functions:
            flags.append("fragrance/perfuming")
        if "alcohol" in n and not any(
            safe in n for safe in ["cetyl", "cetearyl", "stearyl", "behenyl", "arachidyl"]
        ):
            flags.append("alcohol_check")
        if any(k in n for k in ["peg-", "peg ", "polyethylene glycol"]):
            flags.append("peg")
        if any(k in n for k in ["paraben", "methylparaben", "propylparaben", "butylparaben"]):
            flags.append("paraben")
        if "sulfate" in n or "sulphate" in n:
            flags.append("sulfate")
        if "formaldehyde" in n or "dmdm hydantoin" in n or "quaternium-15" in n:
            flags.append("formaldehyde_releaser_check")
        return flags
