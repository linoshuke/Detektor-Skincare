"""Run the offline evaluation suite and emit one JSON/console summary.

This is the single command to run before a freeze or before claiming a number.
It does not touch networked APIs beyond what the called scripts themselves do
(all of them are offline/fake in this repo).

Run: uv run python scripts/eval_all.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/reports/eval_all.json"

COMMANDS = [
    ["uv", "run", "python", "scripts/eval_intent.py"],
    ["uv", "run", "python", "scripts/eval_entities.py"],
    ["uv", "run", "python", "scripts/eval_ingredients.py"],
    ["uv", "run", "python", "scripts/eval_families.py"],
    ["uv", "run", "python", "scripts/eval_agent.py"],
    ["uv", "run", "python", "scripts/audit_obf.py"],
]


def main() -> None:
    results = []
    ok_all = True
    for cmd in COMMANDS:
        print(f"\n$ {' '.join(cmd)}")
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
        tail = "\n".join(out.strip().splitlines()[-20:])
        if proc.stdout:
            print(proc.stdout.rstrip()[-4000:])
        if proc.stderr:
            print(proc.stderr.rstrip()[-2000:])
        results.append({
            "command": cmd,
            "exit_code": proc.returncode,
            "ok": proc.returncode == 0,
            "tail": tail,
        })
        ok_all = ok_all and proc.returncode == 0

    # load key metrics
    def load(rel):
        p = ROOT / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    intent = load("eval/reports/intent_baseline.json")
    entities = load("eval/reports/entity_baseline.json")
    coverage = load("eval/reports/ingredient_coverage.json")
    families = load("eval/reports/family_eval.json")
    agent = load("eval/reports/agent_e2e.json")
    obf = load("eval/reports/obf_audit.json")

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "ok": ok_all,
        "commands": results,
        "metrics": {
            "intent_test": ((intent or {}).get("test") or {}),
            "intent_dev": ((intent or {}).get("dev") or {}),
            "entities": {
                "brand_accuracy": (entities or {}).get("brand_accuracy"),
                "clarify_accuracy": (entities or {}).get("clarify_accuracy"),
                "compare_ref_set_accuracy": (entities or {}).get("compare_ref_set_accuracy"),
            },
            "ingredient_coverage": {
                "exact_kb_coverage": ((coverage or {}).get("all") or {}).get("exact_kb_coverage"),
                "oov_n": ((coverage or {}).get("all") or {}).get("oov_n"),
                "token_coverage_mean": ((coverage or {}).get("all") or {}).get("token_coverage_mean"),
            },
            "families": {
                "kb_consistency_f1": (((families or {}).get("kb_consistency") or {}).get("micro_f1")),
                "rules_only_f1": (((families or {}).get("rules_only") or {}).get("micro_f1")),
                "alias_consistency": (((families or {}).get("aliases") or {}).get("consistency")),
                "obf_determined_rate": (((families or {}).get("obf_corpus") or {}).get("determined_rate")),
                "oov_abstention_rate": (((families or {}).get("oov_corpus") or {}).get("abstention_rate")),
                "overlay_obf_determined_rate": (
                    ((families or {}).get("obf_corpus_overlay") or {}).get("determined_rate")
                ),
                "overlay_oov_abstention_rate": (
                    ((families or {}).get("oov_corpus_overlay") or {}).get("abstention_rate")
                ),
            },
            "agent_e2e": {
                "total": (agent or {}).get("n"),
                "passed": (agent or {}).get("passed"),
                "failed": (agent or {}).get("failure_count"),
            },
            "obf_audit": {
                "n_products": (obf or {}).get("n_unique_products"),
                "ingredients_text_pct": ((obf or {}).get("field_missing_rate") or {}).get("ingredients_text"),
            },
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n== eval_all summary ==")
    print(json.dumps(summary["metrics"], indent=2, ensure_ascii=False))
    print(f"Saved -> {OUT}")
    raise SystemExit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
