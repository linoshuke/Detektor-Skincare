from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent import assessments, comparison, resolution, verdict
from agent.context import AgentServices
from agent.planner import Step
from agent.schemas import AgentReport, Product
from agent.support import add_product_evidence


@dataclass
class StepResult:
    result: Any = None
    source: str | None = None
    evidence_ids: list[str] = field(default_factory=list)
    ok: bool = True
    error: str | None = None


@dataclass
class RunState:
    query: str
    entities: dict[str, Any]
    report: AgentReport
    product: Product | None = None
    candidates: list[Product] = field(default_factory=list)


class StepRunner:
    def __init__(self, services: AgentServices) -> None:
        self.services = services
        self.handlers = {
            "clarify": self._clarify,
            "search_products": self._search_products,
            "resolve_product": self._resolve_product,
            "get_product": self._get_product,
            "get_halal_status": self._get_halal,
            "get_bpom_status": self._get_bpom,
            "analyze_ingredients": self._analyze_ingredients,
            "check_expiry": self._check_expiry,
            "compare_products": self._compare_products,
            "build_verdict": self._build_verdict,
            "propose_save_report": self._propose_save,
        }

    def execute(self, step: Step, state: RunState, step_no: int) -> StepResult:
        handler = self.handlers.get(step.tool)
        if handler is None:
            self.services.console.print(f"[yellow]Unknown tool {step.tool}[/yellow]")
            return StepResult(result={"error": "unknown_tool"}, ok=False, error="unknown_tool")
        return handler(step, state, step_no)

    def _clarify(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] clarify()")
        query = (state.entities.get("product_name") or state.query).strip()
        suggestion = state.entities.get("brand_suggestion") or {}
        if suggestion and not state.entities.get("brand"):
            message = (
                f"Nama brand '{suggestion.get('matched')}' belum saya kenali secara pasti. "
                f"Maksud Anda {suggestion.get('brand')}? "
                "Jawab dengan nama brand/produk lengkap atau kirim barcode agar saya tidak salah cek."
            )
        else:
            message = (
                "Saya perlu info lebih spesifik supaya cek akurat. "
                "Sebutkan: nama produk lengkap/brand + varian, atau barcode. "
                f"(Input terdeteksi: '{query}')"
            )

        state.report.clarifications.append(message)
        state.report.missing_data.append("klarifikasi_diperlukan")
        self.services.console.print(f"  -> [yellow]{message}[/yellow]")
        return StepResult(
            result={"clarification": message, "brand_suggestion": suggestion or None},
            source="rule-engine",
        )

    def _search_products(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(
            f"[cyan]Step {step_no}[/cyan] [TOOL] search_products({step.args})"
        )
        if hasattr(self.services.obf, "search_with_trace"):
            result, tried = self.services.obf.search_with_trace(**step.args)
        else:
            result = self.services.obf.search(**step.args)
            tried = [step.args.get("query", "")]

        state.candidates = result
        state.report.candidates = result
        api_error = getattr(self.services.obf, "last_error", None)
        if api_error:
            state.report.missing_data.append("openbeautyfacts_error")
        elif not result:
            state.report.missing_data.append("product_not_found_obf")

        ev = self.services.evidence.add(
            "search_result",
            {
                "query": step.args.get("query"),
                "queries_tried": tried,
                "count": len(result),
                "error": api_error,
            },
            source="openbeautyfacts",
            url=self.services.obf.base_url,
            url_kind="api_endpoint",
            confidence=0.8 if result else 0.2,
            status="verified" if result else ("unknown" if api_error else "not_found"),
            note=(
                f"Pencarian OBF gagal: {api_error}"
                if api_error
                else (
                    None
                    if result
                    else "Tidak ada kandidat pada pencarian OBF (variasi query sudah dicoba)."
                )
            ),
        )
        if api_error:
            self.services.console.print(f"  -> [yellow]OBF error: {api_error}[/yellow]")
        else:
            self.services.console.print(f"  -> {len(result)} kandidat ditemukan")
        return StepResult(result=result, source="openbeautyfacts", evidence_ids=[ev.id])

    def _resolve_product(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] resolve_product()")
        resolved = resolution.resolve_product(
            state.candidates,
            state.entities,
            state.query,
            state.report,
            self.services,
            set_global=True,
        )
        state.product = resolved.product
        result = {
            "selected": resolved.product.name if resolved.product else None,
            "barcode": resolved.product.barcode if resolved.product else None,
            "brand": resolved.product.brand if resolved.product else None,
            "candidates": len(state.candidates),
            "ambiguous": resolved.ambiguous,
            "score": resolved.score,
            "hitl_status": state.report.hitl.status if state.report.hitl else None,
        }
        if resolved.product:
            self.services.console.print(
                f"  -> dipilih: [green]{resolved.product.name}[/green] "
                f"({resolved.product.brand}) barcode={resolved.product.barcode} "
                f"ambiguous={resolved.ambiguous}"
            )
        else:
            self.services.console.print(
                "  -> [yellow]menunggu pemilihan kandidat oleh manusia[/yellow]"
            )
        return StepResult(
            result=result,
            source="local-selection",
            evidence_ids=self.services.evidence.ids_for("product_match"),
        )

    def _get_product(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(
            f"[cyan]Step {step_no}[/cyan] [TOOL] get_product({step.args})"
        )
        result = self.services.obf.get_by_barcode(**step.args)
        if result:
            state.product = result
            state.report.product = result
            ev = add_product_evidence(
                self.services.evidence,
                result,
                state.query,
                confidence=0.98,
                match_type="barcode",
                needs_verification=False,
            )
            self.services.console.print(f"  -> [green]{result.name}[/green] ({result.brand})")
            return StepResult(result=result, source="openbeautyfacts", evidence_ids=[ev.id])

        api_error = getattr(self.services.obf, "last_error", None)
        if api_error:
            state.report.missing_data.append("openbeautyfacts_error")
        else:
            state.report.missing_data.append("detail_produk_tidak_ditemukan")
        ev = self.services.evidence.add(
            "product_match",
            {"query": state.query, "barcode": step.args.get("barcode"), "error": api_error},
            source="openbeautyfacts",
            url=self.services.obf.base_url,
            url_kind="api_endpoint",
            confidence=0.1,
            status="unknown" if api_error else "not_found",
            note=(
                f"Lookup barcode gagal: {api_error}"
                if api_error
                else "Tidak ada produk untuk barcode tersebut di OBF."
            ),
        )
        self.services.console.print("  -> [yellow]detail produk tidak ditemukan[/yellow]")
        return StepResult(result=result, source="openbeautyfacts", evidence_ids=[ev.id])

    def _get_halal(self, step: Step, state: RunState, step_no: int) -> StepResult:
        query = (
            step.args.get("query")
            or (state.product.brand if state.product else None)
            or (state.product.name if state.product else None)
            or state.query
        )
        self.services.console.print(
            f"[cyan]Step {step_no}[/cyan] [TOOL] get_halal_status(query={query!r})"
        )
        result = assessments.get_halal(state.product, query, state.report, self.services)
        self.services.console.print(f"  -> status halal: {result.status} ({result.source})")
        return StepResult(
            result=result,
            source=result.source,
            evidence_ids=self.services.evidence.ids_for("halal_status"),
        )

    def _get_bpom(self, step: Step, state: RunState, step_no: int) -> StepResult:
        query = step.args.get("query") or (state.product.name if state.product else None) or state.query
        self.services.console.print(
            f"[cyan]Step {step_no}[/cyan] [TOOL] get_bpom_status(query={query!r})"
        )
        result = assessments.get_bpom(state.product, query, state.report, self.services)
        self.services.console.print(f"  -> status BPOM: {result.status}")
        return StepResult(
            result=result,
            source=result.source,
            evidence_ids=self.services.evidence.ids_for("bpom_status"),
        )

    def _analyze_ingredients(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] analyze_ingredients()")
        result = assessments.get_ingredients(state.product, state.report, self.services)
        self.services.console.print(f"  -> {len(result)} bahan dianalisis")
        return StepResult(
            result=result,
            source="local-ingredient-model",
            evidence_ids=self.services.evidence.ids_for("ingredient_analysis"),
        )

    def _check_expiry(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] check_expiry()")
        result = assessments.get_expiry(state.product, state.report, self.services)
        self.services.console.print(f"  -> status expired: {result.status}")
        return StepResult(
            result=result,
            source="product-data",
            evidence_ids=self.services.evidence.ids_for("expiry_status"),
        )

    def _compare_products(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] compare_products()")
        result = comparison.run_compare(
            step.args.get("refs") or [],
            state.report,
            state.entities,
            state.query,
            self.services,
        )
        if state.report.product:
            state.product = state.report.product
        state.candidates = state.report.candidates
        count = len(state.report.comparison.sides) if state.report.comparison else 0
        self.services.console.print(f"  -> membandingkan {count} produk")
        return StepResult(
            result=result,
            source="compare-engine",
            evidence_ids=self.services.evidence.ids_for(
                "product_match", "halal_status", "bpom_status", "expiry_status", "ingredient_analysis"
            ),
        )

    def _build_verdict(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] build_verdict()")
        result = verdict.build_verdict(state.report, self.services.evidence)
        state.report.verdict = result
        self.services.console.print(f"  -> risk: {result.get('overall_risk')}")
        return StepResult(
            result=result,
            source="rule-engine",
            evidence_ids=self.services.evidence.ids_for(
                "product_match", "halal_status", "bpom_status", "expiry_status", "ingredient_analysis"
            ),
        )

    def _propose_save(self, step: Step, state: RunState, step_no: int) -> StepResult:
        self.services.console.print(f"[cyan]Step {step_no}[/cyan] [TOOL] propose_save_report()")
        return StepResult(result={"action": "save_report"}, source="local")
