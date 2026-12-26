"""Deterministic ingredient-family classifier with abstention.

Why not a supervised model? The only committed family labels come from
``data/behoss_ingredients.json``: 97 positives across 12 families (2–22 per
family). A multi-label classifier on that signal would memorise the source and
report meaningless F1. Instead this module combines three ranked sources:

1. ``kb``      exact/alias match in the behoss family table (confidence 0.99)
2. ``pattern`` explicit INCI name rules (sulfates, parabens, silicones, …)
3. ``function`` OBF taxonomy functions (perfuming, uv_filter, …)

When no source fires, the result is an explicit abstention (``unknown``), which
callers must surface as "not determined", never as "no risk".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from agent.settings import DATA_DIR
from agent.tools.ingredient_overlays import IngredientOverlays
from agent.tools.ingredients import IngredientKB, normalize_name

FAMILIES_PATH = str(DATA_DIR / "ingredient_families.json")

# The 26 fragrance allergens that must be labelled in the EU. Matching these is
# a name lookup, not an inference: the family assignment is definitional.
EU_ALLERGENS = {
    "amyl cinnamal", "amylcinnamyl alcohol", "anise alcohol", "benzyl alcohol",
    "benzyl benzoate", "benzyl cinnamate", "benzyl salicylate", "butylphenyl methylpropional",
    "cinnamal", "cinnamyl alcohol", "citral", "citronellol", "coumarin", "eugenol",
    "farnesol", "geraniol", "hexyl cinnamal", "hydroxycitronellal", "hydroxyisohexyl 3 cyclohexene carboxaldehyde",
    "isoeugenol", "limonene", "linalool", "methyl 2 octynoate", "alpha isomethyl ionone",
    "evernia prunastri", "evernia furfuracea",
}

ESSENTIAL_OIL_WORDS = {
    "lavender", "lavandula", "tea tree", "melaleuca", "peppermint", "mentha",
    "eucalyptus", "eucalyptol", "rosemary", "rosmarinus", "geranium", "pelargonium",
    "ylang ylang", "cananga", "sandalwood", "santalum", "bergamot", "citrus",
    "lemon", "orange", "grapefruit", "clove", "syzygium", "jasmine", "jasminum",
    "rose", "rosa", "chamomile", "chamomilla", "anthemis", "cedarwood", "patchouli",
    "pogostemon", "vetiver", "frankincense", "neroli", "sage", "salvia", "thyme",
    "thymus", "oregano", "origanum", "cinnamon", "cinnamomum", "citronella",
    "cymbopogon", "cardamom", "elettaria", "ginger", "zingiber", "camphor",
}
# Isolated aroma compounds that behave like essential-oil constituents even
# though their INCI name does not contain the word "oil".
ESSENTIAL_OIL_COMPONENTS = {
    "linalyl acetate", "pinene", "terpineol", "linalool oxide", "eugenyl acetate",
}

DRYING_ALCOHOLS = {"alcohol denat", "denatured alcohol", "ethanol", "sd alcohol", "sd alcohol 40"}
MINERAL_OILS = {"mineral oil", "paraffinum liquidum", "white oil", "liquid paraffin"}
FORMALDEHYDE_RELEASERS = {
    "dmdm hydantoin", "diazolidinyl urea", "imidazolidinyl urea", "quaternium 15",
    "bronopol", "methenamine", "sodium hydroxymethylglycinate",
}
MI_MCI = {
    "methylisothiazolinone", "methylchloroisothiazolinone",
    "methylisothiazolinone methylchloroisothiazolinone",
}
CHEMICAL_UV_FILTERS = {
    "avobenzone", "octocrylene", "oxybenzone", "bemotrizinol", "bisoctrizole",
    "ethylhexyl methoxycinnamate", "octinoxate", "homosalate", "ensulizole",
    "phenylbenzimidazole sulfonic acid", "diethylamino hydroxybenzoyl hexyl benzoate",
    "ethylhexyl triazone", "drometrizole trisiloxane", "methylene bis benzotriazolyl tetramethylbutylphenol",
}

MINERAL_FILTERS = {"zinc oxide", "titanium dioxide", "ci 77891"}

_ALCOHOL_SAFE = ("cetyl", "cetearyl", "stearyl", "behenyl", "arachidyl", "isostearyl", "oleyl")


@dataclass
class FamilyResult:
    families: list[str] = field(default_factory=list)
    confidence: float = 0.0
    source: str = "unknown"
    evidence: list[str] = field(default_factory=list)

    @property
    def determined(self) -> bool:
        return self.source != "unknown"


def _canon(name: str) -> str:
    return normalize_name(name)


class FamilyClassifier:
    def __init__(
        self,
        kb: IngredientKB | None = None,
        path: str | Path = FAMILIES_PATH,
        use_overlay: bool = True,
    ) -> None:
        self.kb = kb or IngredientKB.load()
        self.path = Path(path)
        self.by_ingredient: dict[str, dict[str, Any]] = {}
        self.aliases: dict[str, str] = {}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.by_ingredient = data.get("by_ingredient") or {}
            self.aliases = data.get("aliases") or {}
        if not use_overlay:
            self.overlays = None
        else:
            self.overlays = self.kb.overlays or IngredientOverlays.load()

    # ------------------------------------------------------------- public API
    def classify(self, name: str) -> FamilyResult:
        canon = self._canonical(name)
        if not canon:
            return FamilyResult(source="unknown", evidence=["empty name"])

        kb_hit = self.by_ingredient.get(canon)
        if kb_hit is None and canon in self.aliases:
            kb_hit = self.by_ingredient.get(self.aliases[canon])
        if kb_hit is not None:
            return FamilyResult(
                families=list(kb_hit.get("families") or []),
                confidence=0.99,
                source="kb",
                evidence=[f"behoss entry for {canon}"],
            )

        overlay = self._overlay_families(name, canon)
        rules = self._pattern(canon)
        if rules or overlay:
            families = sorted(rules | set(overlay))
            evidence = [f"INCI pattern: {f}" for f in sorted(rules)]
            evidence += [f"Overlay flag: {f}" for f in overlay]
            source = "pattern" if not overlay else ("overlay" if not rules else "pattern+overlay")
            confidence = 0.9 if (len(rules) == 1 and not overlay) else 0.85
            return FamilyResult(
                families=families,
                confidence=confidence,
                source=source,
                evidence=evidence,
            )

        funcs = self._functions(canon)
        mapped = self._from_functions(canon, funcs)
        if mapped or overlay:
            families = sorted(mapped | set(overlay))
            evidence = [f"OBF function: {f}" for f in funcs]
            evidence += [f"Overlay flag: {f}" for f in overlay]
            source = "overlay" if not mapped else ("function" if not overlay else "function+overlay")
            return FamilyResult(
                families=families,
                confidence=0.85 if overlay else 0.7,
                source=source,
                evidence=evidence,
            )

        return FamilyResult(source="unknown", evidence=["no KB entry, pattern, or function match"])

    # --------------------------------------------------------------- internals
    def _canonical(self, name: str) -> str:
        canon = _canon(name)
        if canon in self.by_ingredient:
            return canon
        alias = self.aliases.get(canon)
        if alias:
            return alias
        return canon

    def _overlay_families(self, name: str, canon: str) -> list[str]:
        if self.overlays is None:
            return []
        found: set[str] = set()
        keys = dict.fromkeys(
            (normalize_name(name), canon, self.kb.synonyms.get(normalize_name(name), ""))
        )
        for key in keys:
            if not key:
                continue
            found.update(self.overlays.flags_for(key))
            if self.overlays.is_eu_allergen(key):
                found.add("eu-allergens")
        return sorted(found)

    def _functions(self, name: str) -> list[str]:
        entry = self.kb.lookup(name)
        if not entry:
            return []
        return [str(f).lower().replace("-", "_") for f in entry.get("functions") or []]

    @staticmethod
    def _is_word(name: str, *words: str) -> bool:
        return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", name) for w in words)

    def _pattern(self, name: str) -> set[str]:
        out: set[str] = set()

        if re.search(r"(?:^|\b)(?:parfum|fragrance|aroma)(?:\b|$)", name):
            out.add("fragrance")
        if name in DRYING_ALCOHOLS:
            out.add("drying-alcohol")
        elif "alcohol" in name and not any(safe in name for safe in _ALCOHOL_SAFE):
            # Unknown alcohol with no safe-chain prefix: do not guess a family.
            pass
        if "sulfate" in name or "sulphate" in name:
            out.add("sulfates")
        if re.search(r"(?:^|\b)paraben(?:s)?(?:\b|$)", name) or "paraben" in name:
            out.add("parabens")
        if re.search(r"(?:cone|siloxane|conol)$", name) and len(name) > 5:
            out.add("silicones")
        if name in MI_MCI or "isothiazolinone" in name:
            out.add("mi-mci")
        if name in FORMALDEHYDE_RELEASERS or "quaternium 15" in name:
            out.add("formaldehyde-releasers")
        if name in MINERAL_OILS:
            out.add("mineral-oil")
        if "lanolin" in name or "wool wax" in name:
            out.add("lanolin")
        if name in CHEMICAL_UV_FILTERS:
            out.add("chemical-uv-filters")
        if name in EU_ALLERGENS or any(a in name for a in ("linalool", "limonene", "citronellol", "geraniol", "eugenol", "coumarin")):
            if name not in MINERAL_FILTERS:
                out.add("eu-allergens")
        is_oil = name.endswith(" oil") or " oil extract" in name
        if name in ESSENTIAL_OIL_COMPONENTS or (
            is_oil and any(w in name for w in ESSENTIAL_OIL_WORDS)
        ):
            out.add("essential-oils")
        return out

    def _from_functions(self, name: str, funcs: Iterable[str]) -> set[str]:
        out: set[str] = set()
        fset = set(funcs)
        if "uv_filter" in fset and name not in MINERAL_FILTERS and "ci " not in name:
            out.add("chemical-uv-filters")
        if ("surfactant" in fset or "cleansing" in fset) and (
            "sulfate" in name or "sulphate" in name
        ):
            out.add("sulfates")
        return out


def family_labels(result: FamilyResult) -> list[str]:
    """Stable, human-readable labels for reports."""
    return [f"family:{f}" for f in result.families]
