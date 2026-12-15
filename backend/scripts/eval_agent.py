"""Offline end-to-end evaluation of the agent.

Runs 30 deterministic scenarios against fake OBF/halal/ingredient tools and
checks behavioural invariants: risk scope, evidence status, save gating, HITL,
and graceful degradation for timeout/401/empty/malformed APIs.

No network, no LLM. Run: python scripts/eval_agent.py
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rich.console import Console  # noqa: E402

from agent.core import SkincareAgent  # noqa: E402
from tests.fakes import FakeHalal, FakeIngredients, FakeOBF  # noqa: E402

SCENARIOS = ROOT / "eval/golden_scenarios.jsonl"
OUT = ROOT / "eval/reports/agent_e2e.json"


def load_scenarios(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


class Checker:
    def __init__(self, scn: dict, report, agent: SkincareAgent):
        self.scn = scn
        self.report = report
        self.agent = agent
        self.results: list[dict] = []

    def add(self, name: str, ok: bool, expected, actual) -> None:
        self.results.append(
            {"check": name, "ok": bool(ok), "expected": expected, "actual": actual}
        )

    def _claims(self, claim: str):
        return [e for e in self.report.evidence if e.claim == claim]

    def run(self) -> list[dict]:
        e = self.scn.get("expect") or {}
        rep = self.report

        if "intents" in e:
            self.add("intents", rep.intents == e["intents"], e["intents"], rep.intents)
        if "risk" in e:
            risk = rep.verdict.get("overall_risk")
            self.add("risk", risk in e["risk"], e["risk"], risk)
        for attr, key in (
            ("halal_status", "halal"),
            ("bpom_status", "bpom"),
            ("expiry_status", "expiry"),
        ):
            if attr in e:
                obj = getattr(rep, key)
                status = obj.status if obj else None
                self.add(attr, status in e[attr], e[attr], status)
        if "product" in e:
            self.add("product", bool(rep.product) is e["product"], e["product"], bool(rep.product))
        if "product_name_contains" in e:
            name = (rep.product.name if rep.product else "") or ""
            want = e["product_name_contains"].lower()
            self.add("product_name_contains", want in name.lower(), want, name)
        if "ingredients_count" in e:
            self.add(
                "ingredients_count",
                len(rep.ingredients) == e["ingredients_count"],
                e["ingredients_count"],
                len(rep.ingredients),
            )
        if "flags_include" in e:
            flags = rep.verdict.get("ingredient_flags") or []
            missing = [f for f in e["flags_include"] if f not in flags]
            self.add("flags_include", not missing, e["flags_include"], flags)

        if "requested" in e:
            self.add(
                "requested",
                (rep.verdict.get("requested") or []) == e["requested"],
                e["requested"],
                rep.verdict.get("requested"),
            )
        if "not_requested" in e:
            got = rep.verdict.get("not_requested") or []
            self.add(
                "not_requested",
                sorted(got) == sorted(e["not_requested"]),
                e["not_requested"],
                got,
            )

        for key in ("missing_required", "missing_absent"):
            if key in e:
                for item in e[key]:
                    present = item in rep.missing_data
                    ok = present if key == "missing_required" else not present
                    self.add(f"{key}:{item}", ok, not present, present)

        if "saved" in e:
            saved = bool(rep.data_quality.get("saved"))
            ok = saved is e["saved"]
            if ok and e["saved"]:
                path = self.agent.last_saved_path
                ok = bool(path and Path(path).exists())
            self.add("saved", ok, e["saved"], saved)
        if "save_blocked_reason_contains" in e:
            reason = str(rep.data_quality.get("save_blocked_reason") or "")
            want = e["save_blocked_reason_contains"].lower()
            self.add("save_blocked_reason", want in reason.lower(), want, reason)

        if "clarifications_contain" in e:
            blob = " \\n ".join(rep.clarifications).lower()
            for want in e["clarifications_contain"]:
                self.add(f"clarification_contains:{want}", want.lower() in blob, want, rep.clarifications)

        if "hitl_status" in e:
            status = rep.hitl.status if rep.hitl else None
            self.add("hitl_status", status in e["hitl_status"], e["hitl_status"], status)
        if "hitl_selected_by" in e:
            by = rep.hitl.selected_by if rep.hitl else None
            self.add("hitl_selected_by", by in e["hitl_selected_by"], e["hitl_selected_by"], by)
        if "candidates_min" in e:
            n = len(rep.candidates)
            self.add("candidates_min", n >= e["candidates_min"], e["candidates_min"], n)

        if "side_count" in e:
            sides = rep.comparison.sides if rep.comparison else []
            self.add("side_count", len(sides) == e["side_count"], e["side_count"], len(sides))
        if "sides_complete" in e:
            sides = rep.comparison.sides if rep.comparison else []
            complete = bool(sides) and all(s.product is not None for s in sides)
            self.add("sides_complete", complete is e["sides_complete"], e["sides_complete"], complete)
        if "comparison_conclusion_contains" in e:
            conclusion = rep.comparison.conclusion if rep.comparison else ""
            want = e["comparison_conclusion_contains"].lower()
            self.add("comparison_conclusion", want in conclusion.lower(), want, conclusion)

        claims = {ev.claim for ev in rep.evidence}
        if "evidence_claims" in e:
            for claim in e["evidence_claims"]:
                self.add(f"evidence_present:{claim}", claim in claims, True, claim in claims)
        if "evidence_absent_claims" in e:
            for claim in e["evidence_absent_claims"]:
                self.add(f"evidence_absent:{claim}", claim not in claims, False, claim in claims)
        if "evidence_status" in e:
            for claim, allowed in e["evidence_status"].items():
                got = [ev.status for ev in self._claims(claim)]
                ok = bool(got) and all(s in allowed for s in got)
                self.add(f"evidence_status:{claim}", ok, allowed, got)
        if "evidence_url_kinds" in e:
            for claim, allowed in e["evidence_url_kinds"].items():
                got = [ev.url_kind for ev in self._claims(claim)]
                ok = bool(got) and all(k in allowed for k in got)
                self.add(f"evidence_url_kind:{claim}", ok, allowed, got)
        if "not_verified" in e:
            for claim in e["not_verified"]:
                verified = [ev.id for ev in self._claims(claim) if ev.status == "verified"]
                self.add(f"not_verified:{claim}", not verified, "no verified", verified)

        if "evidence_data_contains" in e:
            for claim, expected in e["evidence_data_contains"].items():
                evs = self._claims(claim)
                got = [ev.data for ev in evs]
                ok = bool(evs) and all(
                    all(k in ev.data and ev.data[k] == v for k, v in expected.items())
                    for ev in evs
                )
                self.add(f"evidence_data:{claim}", ok, expected, got[:2])

        if "calls_empty" in e:
            for fake_name in e["calls_empty"]:
                fake = getattr(self.agent, fake_name, None)
                calls = list(getattr(fake, "calls", []) or [])
                self.add(f"calls_empty:{fake_name}", not calls, [], calls)
        return self.results


def run_scenario(scn: dict) -> dict:
    obf = FakeOBF(**scn.get("obf", {}))
    halal_cfg = scn.get("halal", {})
    halal = FakeHalal(
        halal_mode=halal_cfg.get("halal_mode", "ok"),
        bpom_mode=halal_cfg.get("bpom_mode", "ok"),
    )
    save_dir = Path(tempfile.mkdtemp(prefix=f"detektor-{scn['id']}-"))
    agent = SkincareAgent(
        obf=obf,
        halal=halal,
        ingredients=FakeIngredients(),
        intent_clf=None,
        console=Console(file=io.StringIO(), width=140),
        interactive=False,
        auto_select=scn.get("auto_select"),
        save_reports=scn.get("save_reports", True),
        save_dir=save_dir,
    )
    report = agent.run(
        scn["query"],
        auto_approve=scn.get("auto_approve", True),
        user_data=scn.get("user_data") or None,
    )
    checks = Checker(scn, report, agent).run()
    failed = [c for c in checks if not c["ok"]]
    return {
        "id": scn["id"],
        "category": scn["category"],
        "query": scn["query"],
        "ok": not failed,
        "risk": report.verdict.get("overall_risk"),
        "saved": bool(report.data_quality.get("saved")),
        "hitl": report.hitl.status if report.hitl else None,
        "checks": checks,
        "failed": failed,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", default=str(SCENARIOS))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    scenarios = load_scenarios(Path(args.scenarios))
    results = [run_scenario(s) for s in scenarios]
    passed = sum(1 for r in results if r["ok"])

    by_category: dict[str, dict[str, int]] = {}
    for r in results:
        c = by_category.setdefault(r["category"], {"n": 0, "passed": 0})
        c["n"] += 1
        c["passed"] += int(r["ok"])

    failures = [
        {
            "id": r["id"],
            "category": r["category"],
            "query": r["query"],
            "risk": r["risk"],
            "failed": r["failed"],
        }
        for r in results
        if not r["ok"]
    ]
    report = {
        "n": len(results),
        "passed": passed,
        "pass_rate": round(passed / len(results), 3) if results else 0.0,
        "by_category": by_category,
        "failure_count": len(failures),
        "failures": failures,
        "scenarios": [
            {
                "id": r["id"],
                "category": r["category"],
                "query": r["query"],
                "ok": r["ok"],
                "risk": r["risk"],
                "saved": r["saved"],
                "hitl": r["hitl"],
                "checks": len(r["checks"]),
            }
            for r in results
        ],
        "notes": [
            "Offline fakes; no network and no LLM.",
            "Failure modes injected: timeout, 401, empty, malformed, mismatch, missing barcode, expired, ambiguous.",
            "A scenario passes only when every expected invariant holds.",
        ],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"E2E scenarios: {passed}/{len(results)} passed ({report['pass_rate']})")
    for cat, val in by_category.items():
        print(f"  {cat}: {val['passed']}/{val['n']}")
    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"- {f['id']} {f['query']}")
            for c in f["failed"]:
                print(f"    {c['check']}: expected {c['expected']!r}, got {c['actual']!r}")
    if args.verbose:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nwrote {out}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
