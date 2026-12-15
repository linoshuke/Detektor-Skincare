from __future__ import annotations

from pathlib import Path

import pytest

from scripts.eval_agent import load_scenarios, run_scenario

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = load_scenarios(ROOT / "eval/golden_scenarios.jsonl")


@pytest.mark.parametrize("scn", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_golden_scenario(scn):
    result = run_scenario(scn)
    assert result["ok"], f"{result['id']} failures: {result['failed']}"
