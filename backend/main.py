from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from agent.core import SkincareAgent
from app.api_client import (
    DEFAULT_API_URL,
    ApiClient,
    ApiSession,
    clear_session,
    firebase_login_email_password,
    load_session,
    save_session,
)


def build_legacy_parser() -> argparse.ArgumentParser:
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

    # API mode (Phase 4 incremental): keep CLI usable as API client.
    parser.add_argument("--api-url", default=None, help=f"Gunakan backend API (default session/{DEFAULT_API_URL})")
    parser.add_argument("--api-token", default=None, help="Bearer token Firebase (override session)")
    parser.add_argument("--use-api", action="store_true", help="Paksa query lewat backend API")
    return parser


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _run_llm_commands(args: argparse.Namespace) -> bool:
    if not (args.llm_status or args.llm_ping or args.llm_models):
        return False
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
        return True
    if args.llm_models:
        report = run_list_models(config)
        if args.json:
            _print_json(report)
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
        return True
    if args.llm_ping:
        report = run_ping(config)
        if args.json:
            _print_json(report)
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
        return True
    return False


def _resolve_api_session(args: argparse.Namespace) -> ApiSession | None:
    session = load_session()
    api_url = args.api_url or (session.api_url if session else None)
    token = args.api_token or (session.id_token if session else None)
    if not token and not args.use_api and not args.api_url:
        return None
    if not api_url:
        api_url = DEFAULT_API_URL
    if not token:
        return ApiSession(api_url=api_url, id_token="")
    return ApiSession(api_url=api_url, id_token=token, refresh_token=(session.refresh_token if session else None), uid=(session.uid if session else None), email=(session.email if session else None))


def _run_via_api(args: argparse.Namespace, query: str, user_data: dict[str, Any] | None) -> dict[str, Any]:
    session = _resolve_api_session(args)
    if session is None:
        # fallback: local mode requires no session
        raise RuntimeError("API session/token not configured")
    client = ApiClient(session.api_url, session.id_token)
    result = client.create_check(query=query, user_data=user_data)

    hitl = result.get("hitl") or {}
    if result.get("status") == "pending_hitl" and args.select is not None:
        candidates = hitl.get("candidates") or []
        idx = int(args.select)
        if idx < 1 or idx > len(candidates):
            raise RuntimeError(f"--select {idx} di luar range kandidat (1..{len(candidates)})")
        barcode = str((candidates[idx - 1] or {}).get("barcode") or "")
        if not barcode:
            raise RuntimeError("Kandidat terpilih tidak punya barcode")
        result = client.select_candidate(str(result["id"]), barcode)
    return result


def _print_api_result(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        _print_json(result)
        return
    verdict = result.get("verdict") or {}
    print(f"\nRisk: {verdict.get('overall_risk')} (confidence: {verdict.get('confidence')})")
    print(f"Check ID: {result.get('id')}")
    print(f"Status: {result.get('status')}")
    hitl = result.get("hitl") or {}
    if hitl.get("status") == "pending":
        cands = hitl.get("candidates") or []
        if cands:
            print("Kandidat HITL:")
            for c in cands:
                print(f"  {c.get('index')}. {c.get('name')} | {c.get('brand')} | {c.get('barcode')}")
            print("Gunakan: python main.py --use-api --select N \"<query>\" (dengan session login)")


def _handle_auth(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="main.py auth", description="Auth/session untuk API mode")
    sub = parser.add_subparsers(dest="auth_cmd", required=True)

    login = sub.add_parser("login", help="Login Firebase email/password dan simpan session")
    login.add_argument("--api-url", default=DEFAULT_API_URL)
    login.add_argument("--firebase-api-key", required=True, help="Firebase Web API key (Identity Toolkit)")
    login.add_argument("--email", required=True)
    login.add_argument("--password", required=True)

    who = sub.add_parser("whoami", help="Tampilkan session lokal / profil API")
    who.add_argument("--api-url", default=None)

    logout = sub.add_parser("logout", help="Hapus session lokal")

    args = parser.parse_args(argv)

    if args.auth_cmd == "login":
        data = firebase_login_email_password(api_key=args.firebase_api_key, email=args.email, password=args.password)
        session = ApiSession(
            api_url=args.api_url.rstrip("/"),
            id_token=str(data.get("idToken") or ""),
            refresh_token=data.get("refreshToken"),
            uid=data.get("localId"),
            email=data.get("email") or args.email,
        )
        save_session(session)
        # Best-effort fetch /me
        me = None
        try:
            me = ApiClient(session.api_url, session.id_token).me()
        except Exception:
            me = None
        _print_json({"ok": True, "session_saved": True, "api_url": session.api_url, "uid": session.uid, "email": session.email, "me": me})
        return 0

    if args.auth_cmd == "whoami":
        session = load_session()
        if not session:
            print("No local API session. Use: python main.py auth login ...")
            return 1
        api_url = args.api_url or session.api_url
        out: dict[str, Any] = {"session": {"api_url": api_url, "uid": session.uid, "email": session.email, "has_token": bool(session.id_token)}}
        try:
            out["me"] = ApiClient(api_url, session.id_token).me()
        except Exception as exc:
            out["me_error"] = str(exc)
        _print_json(out)
        return 0

    if args.auth_cmd == "logout":
        removed = clear_session()
        _print_json({"ok": True, "removed": removed})
        return 0

    parser.error("unknown auth command")
    return 2


def _handle_api(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="main.py api", description="API client commands")
    sub = parser.add_subparsers(dest="api_cmd", required=True)

    health = sub.add_parser("health", help="Cek /healthz")
    health.add_argument("--api-url", default=None)

    ready = sub.add_parser("ready", help="Cek /readyz")
    ready.add_argument("--api-url", default=None)

    getc = sub.add_parser("get-check", help="Ambil check by id")
    getc.add_argument("check_id")
    getc.add_argument("--api-url", default=None)
    getc.add_argument("--api-token", default=None)

    args = parser.parse_args(argv)
    session = load_session()
    token = args.api_token if hasattr(args, "api_token") else None
    token = token or (session.id_token if session else None)
    api_url = args.api_url or (session.api_url if session else DEFAULT_API_URL)
    client = ApiClient(api_url, token)

    if args.api_cmd == "health":
        _print_json(client.health())
        return 0
    if args.api_cmd == "ready":
        _print_json(client.ready())
        return 0
    if args.api_cmd == "get-check":
        _print_json(client.get_check(args.check_id))
        return 0
    return 2


def _handle_admin(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="main.py admin", description="Admin API commands (butuh session admin)")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--api-url", default=None)
    common.add_argument("--api-token", default=None)
    sub = parser.add_subparsers(dest="admin_cmd", required=True)

    sub.add_parser("llm-status", parents=[common], help="Status config + kuota LLM (DB)")
    sub.add_parser("llm-ping", parents=[common], help="Ping Gemini via API (mencatat kuota)")
    sub.add_parser("llm-models", parents=[common], help="Daftar model Gemini via API (mencatat kuota)")

    calls = sub.add_parser("llm-calls", parents=[common], help="Riwayat pemakaian LLM dari DB")
    calls.add_argument("--limit", type=int, default=50)

    args = parser.parse_args(argv)
    session = load_session()
    token = args.api_token or (session.id_token if session else None)
    api_url = args.api_url or (session.api_url if session else DEFAULT_API_URL)
    client = ApiClient(api_url, token)

    if args.admin_cmd == "llm-status":
        _print_json(client.admin_llm_status())
        return 0
    if args.admin_cmd == "llm-ping":
        _print_json(client.admin_llm_ping())
        return 0
    if args.admin_cmd == "llm-models":
        _print_json(client.admin_llm_models())
        return 0
    if args.admin_cmd == "llm-calls":
        _print_json(client.admin_llm_calls(limit=args.limit))
        return 0
    return 2


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "auth":
        raise SystemExit(_handle_auth(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "api":
        raise SystemExit(_handle_api(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "admin":
        raise SystemExit(_handle_admin(sys.argv[2:]))

    parser = build_legacy_parser()
    args = parser.parse_args()

    if _run_llm_commands(args):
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

    use_api = bool(args.use_api or args.api_url or args.api_token)
    if use_api:
        result = _run_via_api(args, query, user_data or None)
        _print_api_result(result, as_json=args.json)
        return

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
