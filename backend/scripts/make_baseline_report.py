"""Render the baseline report from the machine-readable evaluation outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTENT = ROOT / "eval/reports/intent_baseline.json"
ENTITY = ROOT / "eval/reports/entity_baseline.json"
INGREDIENT = ROOT / "eval/reports/ingredient_coverage.json"
E2E = ROOT / "eval/reports/agent_e2e.json"
OBF = ROOT / "eval/reports/obf_audit.json"
OUT = ROOT / "eval/reports/baseline_v2.md"


def _block(lines: list[str], name: str, block: dict) -> None:
    if not block:
        lines.append(f"- {name}: tidak tersedia")
        return
    lines.append(
        f"- {name}: n={block.get('n')}, exact={block.get('exact_match')}, "
        f"micro-F1={block.get('micro_f1')}, macro-F1={block.get('macro_f1')}, "
        f"error={block.get('error_count')}"
    )
    ci = block.get("bootstrap") or {}
    if ci:
        lines.append(
            f"  - 95% CI exact {ci.get('exact_95ci')}, micro-F1 {ci.get('micro_f1_95ci')}"
        )


def main() -> None:
    intent = json.loads(INTENT.read_text(encoding="utf-8"))
    entity = json.loads(ENTITY.read_text(encoding="utf-8"))
    ing = json.loads(INGREDIENT.read_text(encoding="utf-8"))
    e2e = json.loads(E2E.read_text(encoding="utf-8")) if E2E.exists() else {}
    obf = json.loads(OBF.read_text(encoding="utf-8")) if OBF.exists() else {}

    lines: list[str] = []
    lines.append("# Agentic Readiness Baseline v2\n")
    lines.append(
        "Dibekukan sebelum perubahan model/rule lanjutan. Definisi label: "
        "`docs/LABEL_SPEC.md`.\n"
    )
    lines.append("## Intent\n")
    lines.append(
        "Angka utama adalah **test split** yang ditulis setelah pekerjaan aturan. "
        "Split dev dipakai untuk iterasi aturan, jadi skornya adalah regression check, "
        "bukan klaim kesiapan.\n"
    )
    _block(lines, "test (headline)", intent.get("test", {}))
    _block(lines, "dev (regression)", intent.get("dev", {}))
    lines.append(f"- Leakage terhadap training: {intent['leakage']['n']} baris "
                 f"({intent['leakage']['rate']}); exact={intent['leakage']['exact']}, "
                 f"near={intent['leakage']['near']}")
    lines.append(f"- Errors: {intent['error_count']}\n")

    lines.append("### Test per label\n")
    for k, v in (intent.get("test", {}).get("per_label") or {}).items():
        lines.append(
            f"- {k}: P={v['precision']} R={v['recall']} F1={v['f1']} support={v['support']}"
        )
    lines.append("")

    lines.append("### Slice utama (semua split)\n")
    for key in (
        "all",
        "dev",
        "test",
        "split:test",
        "tag:generic",
        "tag:multi",
        "tag:typo",
        "tag:code_switch",
        "tag:compare",
    ):
        val = intent["slices"].get(key)
        if val:
            lines.append(
                f"- {key}: n={val['n']}, exact={val['exact_match']}, "
                f"micro={val['micro_f1']}, macro={val['macro_f1']}"
            )
    lines.append("")

    lines.append("### Test errors (dibiarkan, tidak diperbaiki dengan melihat test)\n")
    test_errors = [e for e in intent.get("errors", []) if e.get("group") == "test"]
    if test_errors:
        for e in test_errors:
            lines.append(f"- `{e['text']}` → true {e['true']}, pred {e['pred']}")
    else:
        lines.append("- Tidak ada.")
    lines.append("")

    lines.append("## Entity extraction\n")
    for key in (
        "n",
        "brand_accuracy",
        "barcode_accuracy",
        "clarify_accuracy",
        "name_contains_brand_rate",
        "compare_ref_set_accuracy",
        "compare_ref_count_rate",
    ):
        if entity.get(key) is not None:
            lines.append(f"- {key}: {entity[key]}")
    lines.append(f"- Catatan: {entity.get('circularity_note', '')}\n")

    lines.append("## Ingredient coverage\n")
    lines.append(f"- Corpus: {ing['n']} nama INCI (target 200)")
    for stratum, val in ing["by_stratum"].items():
        lines.append(
            f"- {stratum}: n={val['n']}, exact KB={val['exact_kb_coverage']}, "
            f"token={val['token_coverage_mean']}, parser 1-piece="
            f"{val['parser_single_piece_rate']}, OOV n={val['oov_n']}"
        )
    lines.append(
        f"- Full-list parser: {ing['list_eval']['n_lists']} list, rata-rata "
        f"{ing['list_eval']['mean_ingredients']} bahan/list, unknown rate "
        f"{ing['list_eval']['mean_unknown_rate']}"
    )
    lines.append("")
    lines.append(
        "Catatan kejujuran: `model_function_coverage` **bukan** akurasi. Model "
        "char n-gram terlalu percaya diri pada nama OOV dan cenderung memprediksi "
        "label mayoritas. Karena itu flag risiko hanya memakai fungsi dari KB, "
        "bukan prediksi model."
    )
    lines.append("")

    lines.append("## Agent end-to-end (offline)\n")
    if e2e:
        lines.append(
            f"- Skenario: {e2e.get('passed')}/{e2e.get('n')} lulus "
            f"(pass rate {e2e.get('pass_rate')})."
        )
        for cat, val in (e2e.get("by_category") or {}).items():
            lines.append(f"  - {cat}: {val['passed']}/{val['n']}")
        lines.append(
            "- Fake deterministik; failure mode disuntik: timeout, 401, empty, "
            "malformed, mismatch, barcode hilang, expired, kandidat ambigu."
        )
        lines.append(
            "- Skenario lulus hanya jika semua invariant terpenuhi (risk, status, "
            "evidence, save gating, HITL, dan tool yang tidak dipanggil)."
        )
    else:
        lines.append("- Tidak tersedia.")
    lines.append("")

    lines.append("## OBF data audit\n")
    if obf:
        lines.append(
            f"- Cache: {obf['n_cached_queries']} query, "
            f"{obf['n_unique_products']} produk unik, "
            f"query tanpa hasil {obf['zero_result_rate']}."
        )
        for field, miss in (obf.get("field_missing_rate") or {}).items():
            lines.append(f"- `{field}` hilang: {miss}")
        lines.append(
            f"- Kualitas komposisi: {obf.get('ingredient_quality')} "
            f"(usable rate {obf.get('ingredient_usable_rate')})."
        )
        lines.append(
            f"- Label halal di `labels_tags`: {obf.get('labels_halal_tagged')} record."
        )
        lines.append("- Detail dan implikasi: `docs/OBF_LIMITATIONS.md`.")
    else:
        lines.append("- Tidak tersedia.")
    lines.append("")

    lines.append("## Known gaps (jujur)\n")
    lines.append("- Kedua split intent disusun satu analis; belum dua anotator independen.")
    lines.append("- Test split ditulis setelah aturan; ini bukan uji buta sepenuhnya.")
    lines.append("- Dua error test dibiarkan sebagai bukti keterbatasan, bukan dihapus.")
    lines.append("- Entity brand accuracy masih sebagian sirkular dengan gazetteer.")
    lines.append("- OBF Indonesia tetap sparse; corpus `obf_cache` sengaja noisy.")
    lines.append("- Skor intent tinggi tidak berarti alur E2E benar; lihat evaluasi skenario.")
    lines.append(
        "- E2E memakai fake, bukan API live; kegagalan jaringan nyata tetap bisa "
        "berbeda."
    )

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
