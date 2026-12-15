from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from rich.console import Console

from agent.evidence import EvidenceCollector
from agent.tools.halal import HalalClient
from agent.tools.ingredients import IngredientClassifier
from agent.tools.obf import OBFClient


@dataclass
class AgentServices:
    obf: OBFClient
    halal: HalalClient
    ingredients: IngredientClassifier
    console: Console
    evidence: EvidenceCollector
    user_data: dict[str, Any]
    interactive: bool
    auto_select: int | None
    input_fn: Callable[[str], str]
