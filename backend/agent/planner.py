from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Step:
    tool: str
    args: dict[str, Any]
    reason: str = ""


@dataclass
class Plan:
    steps: list[Step] = field(default_factory=list)


class Planner:
    """Rule-based planner (deterministic, auditable)."""

    def build(self, query: str, intents: list[str], entities: dict[str, Any]) -> Plan:
        steps: list[Step] = []
        barcode = entities.get("barcode")
        name = entities.get("product_name") or entities.get("brand") or query
        brand = entities.get("brand")
        bpom_no = entities.get("bpom_no")

        # compare has its own multi-product flow
        if "compare" in intents:
            refs = entities.get("product_refs") or entities.get("compare_refs") or []
            steps.append(
                Step(
                    "compare_products",
                    {"refs": refs},
                    "Bandingkan 2+ produk; resolve masing-masing dan tampilkan status per atribut.",
                )
            )
            steps.append(Step("build_verdict", {}, "Susun verdict perbandingan berbasis bukti."))
            steps.append(Step("propose_save_report", {}, "Siapkan laporan dan minta persetujuan sebelum menyimpan."))
            return Plan(steps=steps)

        # clarify first when entity is too weak
        if "clarify" in intents or (entities.get("needs_clarification") and not barcode):
            reason = "Informasi produk belum cukup spesifik; minta klarifikasi user."
            if entities.get("brand_suggestion") and not entities.get("brand"):
                s = entities["brand_suggestion"]
                reason = f"Nama brand mirip '{s.get('matched')}' (mungkin {s.get('brand')}); minta konfirmasi sebelum mencari."
            steps.append(Step("clarify", {"query": query}, reason))
            steps.append(Step("build_verdict", {}, "Susun status unknown/needs clarification."))
            steps.append(Step("propose_save_report", {}, "Siapkan laporan dan minta persetujuan sebelum menyimpan."))
            return Plan(steps=steps)

        if barcode:
            steps.append(Step("get_product", {"barcode": barcode}, "Barcode terdeteksi; ambil detail produk langsung."))
        else:
            steps.append(Step("search_products", {"query": name, "limit": 5}, "Cari kandidat produk di Open Beauty Facts."))
            steps.append(Step("resolve_product", {}, "Pilih kandidat produk terbaik (butuh konfirmasi user jika ambigu)."))

        wants_halal = "check_halal" in intents
        wants_bpom = "check_bpom" in intents
        wants_ingredients = "check_ingredients" in intents
        wants_expiry = "check_expiry" in intents

        if wants_halal:
            steps.append(Step("get_halal_status", {"query": brand or name}, "Cek status sertifikat halal (BPJPH/MUI via API)."))
        if wants_bpom:
            steps.append(Step("get_bpom_status", {"query": bpom_no or name}, "Cek indikasi izin edar BPOM (sumber API publik)."))
        if wants_ingredients:
            steps.append(Step("analyze_ingredients", {}, "Analisis fungsi bahan dari komposisi produk."))
        if wants_expiry:
            steps.append(Step("check_expiry", {}, "Cek indikasi expired/PAO dari data produk."))

        steps.append(Step("build_verdict", {}, "Susun verdict berbasis bukti."))
        steps.append(Step("propose_save_report", {}, "Siapkan laporan dan minta persetujuan sebelum menyimpan."))
        return Plan(steps=steps)
