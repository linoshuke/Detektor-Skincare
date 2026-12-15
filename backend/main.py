from __future__ import annotations

import argparse
import json
import sys

from agent.core import SkincareAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detektor Skincare Agentic (hybrid, tanpa LLM API)"
    )
    parser.add_argument("query", nargs="?", help="Contoh: 'cek wardah sunscreen'")
    parser.add_argument(
        "--approve",
        action="store_true",
        help="Auto-approve simpan laporan (untuk testing)",
    )
    parser.add_argument("--json", action="store_true", help="Cetak JSON report ke stdout")
    parser.add_argument(
        "--select",
        type=int,
        metavar="N",
        help="Pilih kandidat HITL nomor N secara non-interaktif (1-based)",
    )
    parser.add_argument(
        "--no-interactive",
        action="store_true",
        help="Jangan pernah minta input; kandidat ambigu dibiarkan pending",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Jangan tulis laporan ke disk (tetap tampilkan verdict)",
    )
    parser.add_argument(
        "--save-dir",
        default="logs/runs",
        help="Direktori penyimpanan laporan (default: logs/runs)",
    )
    parser.add_argument(
        "--user-expiry",
        metavar="YYYY-MM-DD",
        help="Tanggal expired dari kemasan fisik yang diketik user",
    )
    parser.add_argument(
        "--user-pao",
        metavar="12M",
        help="PAO/bulan setelah dibuka dari kemasan fisik",
    )
    parser.add_argument(
        "--ingredients-text",
        metavar="TEXT",
        help="Komposisi dari label fisik bila data produk tidak punya ingredients",
    )
    parser.add_argument(
        "--llm-status",
        action="store_true",
        help="Tampilkan status konfigurasi Gemini + pemakaian kuota lokal (tanpa network)",
    )
    parser.add_argument(
        "--llm-ping",
        action="store_true",
        help="Kirim 1 request minimal ke Gemini untuk cek koneksi/key/model (mencatat kuota lokal)",
    )
    parser.add_argument(
        "--llm-models",
        action="store_true",
        help="Ambil daftar model Gemini yang mendukung generateContent (mencatat kuota lokal)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.llm_status or args.llm_ping or args.llm_models:
        from agent.llm.diagnostics import (
            load_config,
            print_status,
            run_list_models,
            run_ping,
            status_report,
        )

        config = load_config()
        if args.llm_status:
            print_status(status_report(config))
            return
        if args.llm_models:
            report = run_list_models(config)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                res = report["result"]
                print(f"Gemini models ({res.get('status')}):")
                if not res.get("ok"):
                    print(f"  Error: {res.get('error')}")
                    if res.get("retry_after_s"):
                        print(f"  Retry after: {res.get('retry_after_s')}s")
                else:
                    for m in (res.get("raw") or {}).get("models", []):
                        print(
                            f"  - {m.get('name')} ({m.get('display_name')}) "
                            f"in={m.get('input_token_limit')} out={m.get('output_token_limit')}"
                        )
                usage = report["usage"]
                print(
                    f"  Usage today ({usage['day']} Pacific): "
                    f"{usage['day_requests']} req / {usage['day_tokens']} tokens"
                )
            return
        if args.llm_ping:
            report = run_ping(config)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                res = report["result"]
                print(f"Gemini ping: {res.get('status')}")
                print(f"  Model: {res.get('model')}")
                if res.get("ok"):
                    print(f"  Text: {res.get('text')}")
                    print(
                        "  Tokens: "
                        f"prompt={res.get('prompt_tokens')} output={res.get('output_tokens')} total={res.get('total_tokens')}"
                    )
                    print(f"  Latency: {res.get('latency_ms')} ms")
                else:
                    print(f"  Error: {res.get('error')}")
                    if res.get("retry_after_s"):
                        print(f"  Retry after: {res.get('retry_after_s')}s")
                usage = report["usage"]
                print(
                    f"  Usage today ({usage['day']} Pacific): "
                    f"{usage['day_requests']} req / {usage['day_tokens']} tokens"
                )
            return

    query = args.query
    if not query:
        query = input("Masukkan pertanyaan: ").strip()
    if not query:
        parser.error("query kosong")

    user_data: dict[str, str] = {}
    if args.user_expiry:
        user_data["expiry"] = args.user_expiry
    if args.user_pao:
        user_data["pao"] = args.user_pao
    if args.ingredients_text:
        user_data["ingredients_text"] = args.ingredients_text

    agent = SkincareAgent(
        interactive=False if (args.no_interactive or args.select is not None) else None,
        auto_select=args.select,
        save_reports=not args.no_save,
        save_dir=args.save_dir,
    )
    report = agent.run(
        query,
        auto_approve=args.approve,
        user_data=user_data or None,
    )

    if args.json:
        print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
        return

    verdict = report.verdict or {}
    print(f"\nRisk: {verdict.get('overall_risk')} (confidence: {verdict.get('confidence')})")
    if report.data_quality.get("saved"):
        print(f"Report: {report.data_quality.get('saved_path')}")
    else:
        reason = report.data_quality.get("save_blocked_reason")
        if reason:
            print(f"Report not saved: {reason}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
