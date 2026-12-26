from __future__ import annotations

import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent import assessments, comparison, resolution, support, verdict
from agent.conversation import (
    apply_inherited_provenance,
    compare_refs_for_turn,
    effective_intents,
    inherit_entities,
)
from agent.context import AgentServices
from agent.evidence import EvidenceCollector
from agent.narrative import compose_narrative
from agent.planner import Planner
from agent.schemas import (
    AgentReport,
    BpomResult,
    ComparisonReport,
    ComparisonRow,
    ComparisonSide,
    ExpiryResult,
    HalalResult,
    HitlEvent,
    Product,
    StepLog,
)
from agent.settings import LOGS_DIR, OBF_BASE_URL, USER_AGENT
from agent.steps import RunState, StepRunner
from agent.tools.entities import detect_safety_context, extract_entities
from agent.tools.halal import HalalClient
from agent.tools.ingredients import IngredientClassifier
from agent.tools.intent import IntentClassifier
from agent.tools.obf import OBFClient

_default_console = Console()
_silent_console = Console(file=io.StringIO(), force_terminal=False, color_system=None)

_now = support.now
_preview = support.preview
_tokens = support.tokens
_specific_tokens = support.specific_tokens
_record_match = support.record_match
_halal_with_status = support.halal_with_status
GENERIC_PRODUCT_WORDS = support.GENERIC_PRODUCT_WORDS
MARKETING_WORDS = support.MARKETING_WORDS
ResolveResult = resolution.ResolveResult


class SkincareAgent:
    def __init__(
        self,
        obf: OBFClient | None = None,
        halal: HalalClient | None = None,
        ingredients: IngredientClassifier | None = None,
        intent_clf: IntentClassifier | None = None,
        planner: Planner | None = None,
        console: Console | None = None,
        interactive: bool | None = None,
        auto_select: int | None = None,
        input_fn: Optional[Callable[[str], str]] = None,
        save_reports: bool = True,
        save_dir: str | Path | None = None,
        quiet: bool = False,
    ) -> None:
        self.obf = obf or OBFClient(base_url=OBF_BASE_URL, user_agent=USER_AGENT)
        self.halal = halal or HalalClient()
        self.ingredients = ingredients or IngredientClassifier()
        self.intent_clf = intent_clf or IntentClassifier()
        self.planner = planner or Planner()
        # Only close clients this instance created; injected shared clients are
        # owned by the caller (e.g. API process-level singletons).
        self._owns_obf = obf is None
        self._owns_halal = halal is None
        self.console = _silent_console if quiet else (console or _default_console)
        self.interactive = interactive if interactive is not None else (auto_select is None and sys.stdin.isatty())
        self.auto_select = auto_select
        self.input_fn = input_fn or (lambda prompt: self.console.input(prompt))
        self.save_reports = save_reports
        self.save_dir = Path(save_dir) if save_dir is not None else (LOGS_DIR / "runs")
        self.saved_paths: list[Path] = []
        self.last_saved_path: Path | None = None
        self._ev = EvidenceCollector()
        self._user_data: dict[str, Any] = {}

    def _services(self) -> AgentServices:
        return AgentServices(
            obf=self.obf,
            halal=self.halal,
            ingredients=self.ingredients,
            console=self.console,
            evidence=self._ev,
            user_data=getattr(self, "_user_data", {}),
            interactive=self.interactive,
            auto_select=self.auto_select,
            input_fn=self.input_fn,
        )

    def close(self) -> None:
        for client, owns in ((self.obf, self._owns_obf), (self.halal, self._owns_halal)):
            if not owns:
                continue
            close = getattr(client, "close", None)
            if callable(close):
                close()

    def run(
        self,
        query: str,
        auto_approve: bool = False,
        user_data: dict[str, Any] | None = None,
        selected_barcode: str | None = None,
    ) -> AgentReport:
        report = self.evaluate(query, user_data=user_data, selected_barcode=selected_barcode)
        if self.save_reports:
            self._maybe_save(report, auto_approve=auto_approve)
        else:
            report.data_quality.setdefault("saved", False)
            report.data_quality.setdefault("save_blocked_reason", "saving_disabled")
        return report

    def evaluate(
        self,
        query: str,
        user_data: dict[str, Any] | None = None,
        selected_barcode: str | None = None,
        context_product: Product | None = None,
        context_check_id: str | None = None,
        pending_compare: bool = False,
    ) -> AgentReport:
        """Run the agent and return a report without persisting it.

        This is the API/headless entry point. CLI continues to use ``run()``
        which adds the interactive save prompt. ``context_product`` carries only
        product identity from a previous turn in the same chat session.
        """
        self._ev = EvidenceCollector()
        self._user_data = dict(user_data or {})
        self.last_saved_path = None
        intents = effective_intents(
            query, self.intent_clf.predict(query), context_product, self.intent_clf
        )
        fresh_entities = extract_entities(query)
        safety_context = detect_safety_context(query)
        if safety_context:
            fresh_entities["safety_context"] = safety_context
        entities = inherit_entities(query, fresh_entities, context_product)
        if pending_compare:
            intents = ["compare"]
        if "compare" in intents:
            refs = compare_refs_for_turn(query, fresh_entities, entities, context_product)
            if refs:
                # Explicit compare refs win; never mix single-product context
                # identity into one side of the comparison.
                entities = dict(fresh_entities)
                entities["product_refs"] = refs
                if len(refs) >= 2:
                    entities["compare_refs"] = refs
                entities["brand"] = refs[0].get("brand") or entities.get("brand")
                entities["product_name"] = refs[0].get("product_name") or entities.get("product_name")
                entities["needs_clarification"] = False
                entities["confidence"] = max(float(entities.get("confidence") or 0.0), 0.7)
        if selected_barcode:
            entities = dict(entities)
            entities["barcode"] = str(selected_barcode).strip()
            entities["needs_clarification"] = False
            entities.pop("brand_suggestion", None)
        plan = self.planner.build(query, intents, entities)
        report = AgentReport(query=query, intents=intents, entities=entities)
        state = RunState(query=query, entities=entities, report=report)
        runner = StepRunner(self._services())

        self.console.print(
            Panel.fit(
                f"[bold]Query:[/bold] {query}\n[bold]Intents:[/bold] {intents}\n[bold]Entities:[/bold] {entities}",
                title="Agent Plan",
            )
        )

        step_no = 0
        independent = {"get_halal_status", "get_bpom_status", "analyze_ingredients", "check_expiry"}
        i = 0
        while i < len(plan.steps):
            # Batch consecutive independent assessment steps for speed.
            batch: list[tuple[int, Any]] = []
            j = i
            while j < len(plan.steps) and plan.steps[j].tool in independent:
                step_no += 1
                batch.append((step_no, plan.steps[j]))
                j += 1

            if len(batch) >= 2:
                from threading import Lock

                lock = Lock()
                original_missing = report.missing_data
                # Shared only for missing_data appends inside tool code; all report
                # field assignments happen in worker threads but are merged/applied in
                # deterministic step order on the main thread below.
                class _LockedList(list):
                    def append(self, value):
                        with lock:
                            return super().append(value)

                    def extend(self, values):
                        with lock:
                            return super().extend(values)

                report.missing_data = _LockedList(original_missing)

                def _run_one(item: tuple[int, Any], ctx):
                    n, st = item
                    started = time.time()
                    try:
                        outcome = ctx.run(runner.execute, st, state, n)
                        return n, st, started, outcome, None
                    except Exception as e:
                        return n, st, started, None, e

                # New threads do not inherit ContextVars. Copy the active store
                # override into each task so API cache/quota stay in Postgres.
                tasks = [(item, copy_context()) for item in batch]
                try:
                    with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                        results = list(pool.map(lambda task: _run_one(*task), tasks))
                finally:
                    report.missing_data = list(report.missing_data)

                # Append step logs in original plan order for stable traces.
                results_by_step = {n: (n, st, started, outcome, err) for n, st, started, outcome, err in results}
                for n, st in batch:
                    _, _, started, outcome, err = results_by_step[n]
                    if err is not None or outcome is None:
                        report.missing_data.append(f"tool_error:{st.tool}")
                        self.console.print(f"  -> [red]error:[/red] {err}")
                        report.steps.append(
                            StepLog(
                                step=n,
                                tool=st.tool,
                                args=st.args,
                                ok=False,
                                started_at=support.now(),
                                duration_ms=int((time.time() - started) * 1000),
                                result_preview=support.preview({"error": str(err)}),
                                source=None,
                                decision=st.reason,
                                evidence_ids=[],
                                error=str(err),
                            )
                        )
                    else:
                        report.steps.append(
                            StepLog(
                                step=n,
                                tool=st.tool,
                                args=st.args,
                                ok=outcome.ok,
                                started_at=support.now(),
                                duration_ms=int((time.time() - started) * 1000),
                                result_preview=support.preview(outcome.result),
                                source=outcome.source,
                                decision=st.reason,
                                evidence_ids=outcome.evidence_ids,
                                error=outcome.error,
                            )
                        )
                i = j
                continue

            step = plan.steps[i]
            step_no += 1
            started = time.time()
            ok = True
            result: Any = None
            source: str | None = None
            evidence_ids: list[str] = []
            error: str | None = None
            try:
                outcome = runner.execute(step, state, step_no)
                ok = outcome.ok
                result = outcome.result
                source = outcome.source
                evidence_ids = outcome.evidence_ids
                error = outcome.error
            except Exception as e:
                ok = False
                result = {"error": str(e)}
                error = str(e)
                report.missing_data.append(f"tool_error:{step.tool}")
                self.console.print(f"  -> [red]error:[/red] {e}")

            report.steps.append(
                StepLog(
                    step=step_no,
                    tool=step.tool,
                    args=step.args,
                    ok=ok,
                    started_at=support.now(),
                    duration_ms=int((time.time() - started) * 1000),
                    result_preview=support.preview(result),
                    source=source,
                    decision=step.reason,
                    evidence_ids=evidence_ids,
                    error=error,
                )
            )
            i += 1

        if not report.verdict:
            report.verdict = self._build_verdict(report)
        report.evidence = self._ev.items
        if context_product is not None:
            apply_inherited_provenance(
                report, context_check_id=context_check_id, product=context_product
            )
        report.data_quality = self._data_quality(report)
        compose_narrative(report)
        return report

    def _score_candidates(
        self, candidates: list[Product], entities: dict[str, Any], query: str
    ) -> list[tuple[int, int, Product, bool]]:
        return resolution.score_candidates(candidates, entities, query)

    def _resolve_product(
        self,
        candidates: list[Product],
        entities: dict[str, Any],
        query: str,
        report: AgentReport,
        set_global: bool = True,
        add_evidence: bool = True,
    ) -> ResolveResult:
        return resolution.resolve_product(
            candidates,
            entities,
            query,
            report,
            self._services(),
            set_global=set_global,
            add_evidence=add_evidence,
        )

    def _add_product_evidence(
        self,
        product: Product,
        query: str,
        confidence: float = 0.8,
        status: str = "verified",
        match_type: str | None = None,
        needs_verification: bool | None = None,
    ):
        return support.add_product_evidence(
            self._ev,
            product,
            query,
            confidence=confidence,
            status=status,
            match_type=match_type,
            needs_verification=needs_verification,
        )

    def _get_halal(self, product: Product | None, query: str, report: AgentReport) -> HalalResult:
        return assessments.get_halal(product, query, report, self._services())

    def _get_bpom(self, product: Product | None, query: str, report: AgentReport) -> BpomResult:
        return assessments.get_bpom(product, query, report, self._services())

    def _get_ingredients(self, product: Product | None, report: AgentReport) -> list:
        return assessments.get_ingredients(product, report, self._services())

    def _get_expiry(self, product: Product | None, report: AgentReport) -> ExpiryResult:
        return assessments.get_expiry(product, report, self._services())

    def _run_compare(
        self,
        refs: list[dict[str, Any]],
        report: AgentReport,
        entities: dict[str, Any],
        query: str,
    ) -> ComparisonReport:
        return comparison.run_compare(refs, report, entities, query, self._services())

    def _comparison_rows(self, sides: list[ComparisonSide]) -> list[ComparisonRow]:
        return comparison.comparison_rows(sides, self._services())

    @staticmethod
    def _row_status(values: list[str]) -> str:
        return comparison.row_status(values)

    def _requested_checks(self, report: AgentReport) -> list[str]:
        return verdict.requested_checks(report)

    def _build_verdict(self, report: AgentReport) -> dict[str, Any]:
        return verdict.build_verdict(report, self._ev)

    def _build_single_verdict(self, report: AgentReport) -> dict[str, Any]:
        return verdict.build_single_verdict(report, self._ev)

    def _build_compare_verdict(self, report: AgentReport) -> dict[str, Any]:
        return verdict.build_compare_verdict(report, self._ev)

    def _data_quality(self, report: AgentReport) -> dict[str, Any]:
        fields: dict[str, str] = {}
        if report.product and report.product.data_quality:
            fields.update(report.product.data_quality)
        present = sum(1 for value in fields.values() if value == "present")
        total = len(fields) or 1
        coverage = len(
            [ev for ev in report.evidence if ev.status not in ("unknown", "insufficient_data")]
        )
        return {
            "product_fields": fields,
            "completeness": round(present / total, 3),
            "missing_fields": [key for key, value in fields.items() if value != "present"],
            "evidence_count": len(report.evidence),
            "evidence_coverage": round(coverage / max(len(report.evidence), 1), 3),
            "stale_evidence": [ev.id for ev in report.evidence if (ev.cache_age_s or 0) > 86400],
        }

    def _can_save(self, report: AgentReport) -> tuple[bool, str]:
        if report.hitl and report.hitl.status == "pending":
            return False, "Kandidat produk masih ambigu; pilih kandidat terlebih dahulu."
        if "klarifikasi_diperlukan" in report.missing_data:
            return False, "Query masih butuh klarifikasi."
        if "compare_butuh_dua_produk" in report.missing_data or "compare_butuh_produk_pembanding" in report.missing_data:
            return False, "Compare butuh dua produk yang valid."
        if "compare" in report.intents:
            comp = report.comparison
            if comp is None or len(comp.sides) < 2:
                return False, "Compare butuh dua produk yang valid."
            if any(side.product is None for side in comp.sides):
                return False, "Perbandingan belum lengkap; satu atau lebih produk tidak teridentifikasi."
            ids = [str(side.product.barcode or side.product.name or side.label) for side in comp.sides]
            if len(set(ids)) < len(ids):
                return False, "Compare butuh dua produk yang berbeda."
        if report.comparison is not None:
            if not report.comparison.sides or any(
                side.product is None for side in report.comparison.sides
            ):
                return False, "Perbandingan belum lengkap; satu atau lebih produk tidak teridentifikasi."
        return True, ""

    def _maybe_save(self, report: AgentReport, auto_approve: bool = False) -> None:
        self.console.print()
        table = Table(title="Verdict")
        table.add_column("Field")
        table.add_column("Value")
        verdict_data = report.verdict
        for key in ["overall_risk", "halal", "bpom", "expiry", "confidence"]:
            table.add_row(key.replace("_", " ").title(), str(verdict_data.get(key)))
        table.add_row("Flags", ", ".join(verdict_data.get("ingredient_flags") or []) or "-")
        table.add_row("Reasons", "; ".join(verdict_data.get("reasons") or []) or "-")
        table.add_row("Missing data", ", ".join(report.missing_data) or "-")
        table.add_row("Evidence", str(len(report.evidence)))
        if report.hitl:
            table.add_row("HITL", f"{report.hitl.action}: {report.hitl.status}")
        self.console.print(table)
        for clarification in report.clarifications:
            self.console.print(Panel(clarification, title="Clarification", style="yellow"))

        if not self.save_reports:
            report.data_quality["saved"] = False
            report.data_quality["save_blocked_reason"] = "saving_disabled"
            return

        can_save, reason = self._can_save(report)
        if not can_save:
            report.data_quality["saved"] = False
            report.data_quality["save_blocked_reason"] = reason
            self.console.print(f"[yellow]{reason} Laporan belum disimpan.[/yellow]")
            return

        out_dir = self.save_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"report-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')}.json"
        payload = report.model_dump()
        pending = {
            "action": "save_report",
            "path": str(out),
            "summary": {
                "product": report.product.name if report.product else None,
                "barcode": report.product.barcode if report.product else None,
                "verdict": report.verdict,
                "evidence_count": len(report.evidence),
                "hitl": report.hitl.model_dump() if report.hitl else None,
            },
        }
        self.console.print(
            Panel.fit(json.dumps(pending, ensure_ascii=False, indent=2), title="HITL Approval Required")
        )

        approved = auto_approve
        if not auto_approve:
            if not self.interactive:
                approved = False
            else:
                try:
                    answer = self.input_fn("Simpan laporan ini? [y/N]: ").strip().lower()
                except EOFError:
                    answer = "n"
                approved = answer in ("y", "yes")

        if approved:
            report.hitl = (report.hitl or HitlEvent()).model_copy(
                update={"status": "approved", "approved_at": support.now()}
            )
            report.data_quality["saved"] = True
            report.data_quality["saved_path"] = str(out)
            payload = report.model_dump()
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            self.last_saved_path = out
            self.saved_paths.append(out)
            self.console.print(f"[green]Laporan disimpan:[/green] {out}")
        else:
            if report.hitl and report.hitl.status not in ("not_required", "pending"):
                report.hitl = report.hitl.model_copy(update={"status": "rejected"})
            report.data_quality["saved"] = False
            report.data_quality["save_blocked_reason"] = "rejected_by_user"
            self.console.print("[yellow]Laporan tidak disimpan (ditolak user).[/yellow]")
