"""Read-only loader for the committed ingredient overlay files.

The OBF KB remains the canonical source for names/functions. Overlays only fill
gaps (CosFunc functions when OBF has none), add source-tagged safety families
(CureSkin), or supply a comedogenic rating when the curated KB has no entry.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent.settings import DATA_DIR
from agent.tools.ingredients import normalize_name

logger = logging.getLogger(__name__)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("Failed to load ingredient overlay %s", path, exc_info=True)
        return {}
    if not isinstance(data, dict):
        logger.warning("Ingredient overlay %s is not a JSON object", path)
        return {}
    return data


@dataclass
class IngredientOverlays:
    functions: dict[str, dict[str, Any]] = field(default_factory=dict)
    flags: dict[str, dict[str, Any]] = field(default_factory=dict)
    eu_allergens: set[str] = field(default_factory=set)

    @classmethod
    def load(cls, data_dir: str | Path | None = None) -> "IngredientOverlays":
        root = Path(data_dir) if data_dir is not None else DATA_DIR
        func_data = _load_json(root / "ingredient_functions_cosfunc.json")
        flag_data = _load_json(root / "ingredient_flags_cureskin.json")
        eu_data = _load_json(root / "eu_allergens_2023_1545.json")
        functions = {
            normalize_name(k): v
            for k, v in (func_data.get("by_ingredient") or {}).items()
            if isinstance(v, dict) and normalize_name(k)
        }
        flags = {
            normalize_name(k): v
            for k, v in (flag_data.get("by_ingredient") or {}).items()
            if isinstance(v, dict) and normalize_name(k)
        }
        eu_allergens: set[str] = set()
        for item in eu_data.get("allergens") or []:
            if not isinstance(item, dict):
                continue
            for value in [item.get("inci_name"), item.get("normalized_name")]:
                key = normalize_name(value or "")
                if key:
                    eu_allergens.add(key)
            for alias in item.get("aliases") or []:
                key = normalize_name(alias)
                if key and not key.startswith("annex"):
                    eu_allergens.add(key)
        return cls(functions=functions, flags=flags, eu_allergens=eu_allergens)

    def functions_for(self, name: str) -> list[str]:
        entry = self.functions.get(normalize_name(name))
        return [str(f) for f in (entry or {}).get("functions") or [] if f]

    def flags_for(self, name: str) -> list[str]:
        entry = self.flags.get(normalize_name(name))
        return [str(f) for f in (entry or {}).get("flags") or [] if f]

    def is_eu_allergen(self, name: str) -> bool:
        return normalize_name(name) in self.eu_allergens

    def comedogenic_for(self, name: str) -> int | float | None:
        entry = self.flags.get(normalize_name(name))
        if not entry:
            return None
        rating = entry.get("comedogenic")
        return rating if isinstance(rating, (int, float)) else None
