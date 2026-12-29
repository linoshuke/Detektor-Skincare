"""Read-only smoke test for a Detektor Skincare backend URL."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass

import httpx

DEFAULT_TIMEOUT_S = 30.0
DISALLOWED_ORIGIN = "https://smoke-disallowed.example"
OCR_PREFLIGHT_PATH = "/api/v1/checks/ocr-scans/00000000-0000-0000-0000-000000000000"
SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


class CheckFailed(Exception):
    pass


@dataclass(frozen=True)
class Result:
    name: str
    status: str
    detail: str


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def _json(response: httpx.Response):
    try:
        return response.json()
    except ValueError as exc:
        raise CheckFailed(f"respons bukan JSON (status {response.status_code})") from exc


def _elapsed(response: httpx.Response) -> str:
    return f"{response.elapsed.total_seconds():.2f}s"


def _assert_security_headers(response: httpx.Response) -> None:
    _require(bool(response.headers.get("x-request-id")), "X-Request-ID tidak ada")
    for name, expected in SECURITY_HEADERS.items():
        actual = response.headers.get(name)
        _require(actual == expected, f"{name}={actual!r}, harus {expected!r}")


def _assert_no_store(response: httpx.Response) -> None:
    _require(
        "no-store" in response.headers.get("cache-control", "").lower(),
        "Cache-Control no-store tidak ada",
    )


def _assert_error(response: httpx.Response, status: int, code: str) -> None:
    _require(response.status_code == status, f"status {response.status_code}, harus {status}")
    body = _json(response)
    _require(isinstance(body, dict), "body error bukan object")
    _require(
        isinstance(body.get("detail"), str) and bool(body["detail"].strip()),
        "detail error bukan string",
    )
    error = body.get("error")
    _require(isinstance(error, dict), "error object tidak ada")
    _require(error.get("code") == code, f"error.code={error.get('code')!r}, harus {code!r}")
    request_id = response.headers.get("x-request-id", "")
    _require(bool(request_id), "X-Request-ID tidak ada")
    _require(error.get("request_id") == request_id, "error.request_id != X-Request-ID")
    _assert_security_headers(response)
    _assert_no_store(response)


class Smoke:
    def __init__(
        self,
        client: httpx.Client,
        *,
        origin: str,
        token: str,
        allow_docs: bool,
    ) -> None:
        self.client = client
        self.origin = origin
        self.token = token
        self.allow_docs = allow_docs
        self.results: list[Result] = []

    def _add(self, name: str, status: str, detail: str) -> None:
        self.results.append(Result(name, status, detail))

    def _run(self, name: str, check) -> None:
        try:
            self._add(name, "PASS", check())
        except CheckFailed as exc:
            self._add(name, "FAIL", str(exc))

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return self.client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise CheckFailed(f"{type(exc).__name__}: {exc}") from exc

    def check_health(self) -> str:
        response = self._request("GET", "/healthz")
        _require(response.status_code == 200, f"status {response.status_code}")
        body = _json(response)
        _require(body == {"status": "ok"}, f"body {body!r}")
        _assert_security_headers(response)
        return f"200 {_elapsed(response)}"

    def check_ready(self) -> str:
        response = self._request("GET", "/readyz")
        if response.status_code != 200:
            raise CheckFailed(f"status {response.status_code}: {response.text[:120]}")
        body = _json(response)
        _require(body == {"status": "ready", "db": "ok"}, f"body {body!r}")
        _assert_security_headers(response)
        return f"200 {_elapsed(response)}"

    def check_docs(self) -> str:
        for path in ("/docs", "/redoc", "/openapi.json"):
            response = self._request("GET", path)
            _require(response.status_code == 404, f"{path} status {response.status_code}, harus 404")
        return "/docs, /redoc, /openapi.json -> 404"

    def check_auth_required(self) -> str:
        response = self._request("GET", "/api/v1/me")
        _assert_error(response, 401, "UNAUTHENTICATED")
        return "tanpa token -> 401"

    def check_error_contract(self) -> str:
        not_found = self._request("GET", "/api/v1/smoke-not-found")
        _assert_error(not_found, 404, "NOT_FOUND")
        wrong_method = self._request("DELETE", "/healthz")
        _assert_error(wrong_method, 405, "METHOD_NOT_ALLOWED")
        _require(bool(wrong_method.headers.get("allow")), "header Allow tidak ada")
        return "404/405 format error konsisten"

    def check_cors(self) -> str:
        base_headers = {
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
        preflight = self._request(
            "OPTIONS",
            OCR_PREFLIGHT_PATH,
            headers={"Origin": self.origin, **base_headers},
        )
        _require(preflight.status_code == 200, f"preflight status {preflight.status_code}")
        _require(
            preflight.headers.get("access-control-allow-origin") == self.origin,
            "Access-Control-Allow-Origin preflight tidak cocok",
        )
        methods = {
            item.strip().upper()
            for item in preflight.headers.get("access-control-allow-methods", "").split(",")
            if item.strip()
        }
        _require("PATCH" in methods, "PATCH tidak diizinkan pada preflight")
        allowed_headers = {
            item.strip().lower()
            for item in preflight.headers.get("access-control-allow-headers", "").split(",")
            if item.strip()
        }
        _require(
            {"authorization", "content-type"} <= allowed_headers,
            f"allow headers preflight: {sorted(allowed_headers)}",
        )
        actual = self._request("GET", "/healthz", headers={"Origin": self.origin})
        _require(
            actual.headers.get("access-control-allow-origin") == self.origin,
            "Access-Control-Allow-Origin GET tidak cocok",
        )
        exposed = {
            item.strip().lower()
            for item in actual.headers.get("access-control-expose-headers", "").split(",")
            if item.strip()
        }
        _require(
            {"retry-after", "x-request-id"} <= exposed,
            f"expose headers: {sorted(exposed)}",
        )
        denied_preflight = self._request(
            "OPTIONS",
            OCR_PREFLIGHT_PATH,
            headers={"Origin": DISALLOWED_ORIGIN, **base_headers},
        )
        _require(
            denied_preflight.headers.get("access-control-allow-origin")
            not in {DISALLOWED_ORIGIN, "*"},
            "origin asing diizinkan pada preflight",
        )
        denied_actual = self._request("GET", "/healthz", headers={"Origin": DISALLOWED_ORIGIN})
        _require(
            denied_actual.headers.get("access-control-allow-origin") not in {DISALLOWED_ORIGIN, "*"},
            "origin asing mendapat Access-Control-Allow-Origin",
        )
        return f"preflight, expose header, dan origin asing OK untuk {self.origin}"

    def check_authenticated(self) -> str:
        headers = {"Authorization": f"Bearer {self.token}"}
        me = self._request("GET", "/api/v1/me", headers=headers)
        _require(me.status_code == 200, f"/api/v1/me status {me.status_code}")
        body = _json(me)
        _require(isinstance(body, dict), "body /me bukan object")
        _require(isinstance(body.get("uid"), str) and bool(body["uid"]), "uid kosong")
        _require(isinstance(body.get("is_admin"), bool), "is_admin bukan boolean")
        _require(isinstance(body.get("is_guest"), bool), "is_guest bukan boolean")
        _assert_security_headers(me)
        _assert_no_store(me)

        list_checks = (
            ("/api/v1/chats?limit=1", ("items", "limit", "offset", "next_offset")),
            ("/api/v1/checks?limit=1", ("items", "limit", "offset", "next_offset")),
        )
        for path, keys in list_checks:
            response = self._request("GET", path, headers=headers)
            _require(response.status_code == 200, f"{path} status {response.status_code}")
            payload = _json(response)
            _require(isinstance(payload, dict), f"{path} bukan object")
            _require(isinstance(payload.get("items"), list), f"{path} items bukan list")
            _require(all(key in payload for key in keys), f"{path} field tidak lengkap")
            _assert_no_store(response)

        quota = self._request("GET", "/api/v1/checks/ocr-scans/quota", headers=headers)
        _require(quota.status_code == 200, f"quota status {quota.status_code}")
        quota_body = _json(quota)
        _require(
            isinstance(quota_body, dict)
            and all(key in quota_body for key in ("limit", "used", "remaining", "reset_at")),
            "field quota tidak lengkap",
        )
        _assert_no_store(quota)
        return "token valid: /me, chats, checks, quota OK"

    def run(self) -> list[Result]:
        self._run("healthz", self.check_health)
        self._run("readyz", self.check_ready)
        if self.allow_docs:
            self._add("docs-disabled", "SKIP", "diizinkan oleh --allow-docs")
        else:
            self._run("docs-disabled", self.check_docs)
        self._run("auth-required", self.check_auth_required)
        self._run("error-contract", self.check_error_contract)
        if self.origin:
            self._run("cors", self.check_cors)
        else:
            self._add("cors", "SKIP", "berikan --origin untuk mengecek CORS")
        if self.token:
            self._run("auth-read", self.check_authenticated)
        else:
            self._add("auth-read", "SKIP", "berikan --token atau SMOKE_BEARER_TOKEN")
        return self.results


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smoke test read-only backend Detektor Skincare")
    parser.add_argument("--base-url", required=True, help="URL backend, mis. https://service.onrender.com")
    parser.add_argument("--origin", default="", help="Origin frontend untuk cek CORS, tanpa trailing slash")
    parser.add_argument(
        "--token",
        default="",
        help="Bearer token Firebase untuk cek read-only; lebih aman lewat env SMOKE_BEARER_TOKEN",
    )
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S, help="Timeout per request (detik)")
    parser.add_argument("--allow-docs", action="store_true", help="Jangan gagalkan /docs saat mode dev")
    args = parser.parse_args(argv)
    args.base_url = args.base_url.strip().rstrip("/")
    if not args.base_url.startswith(("http://", "https://")):
        parser.error("--base-url harus diawali http:// atau https://")
    args.origin = args.origin.strip().rstrip("/")
    if args.origin and not args.origin.startswith(("http://", "https://")):
        parser.error("--origin harus diawali http:// atau https://")
    if args.timeout <= 0:
        parser.error("--timeout harus > 0")
    return args


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    token = args.token.strip() or os.environ.get("SMOKE_BEARER_TOKEN", "").strip()
    headers = {"User-Agent": "detektor-skincare-smoke/1.0"}
    with httpx.Client(
        base_url=args.base_url,
        timeout=httpx.Timeout(args.timeout),
        follow_redirects=False,
        headers=headers,
    ) as client:
        smoke = Smoke(client, origin=args.origin, token=token, allow_docs=args.allow_docs)
        results = smoke.run()
    for result in results:
        print(f"{result.status:<4} {result.name}: {result.detail}")
    passed = sum(result.status == "PASS" for result in results)
    failed = sum(result.status == "FAIL" for result in results)
    skipped = sum(result.status == "SKIP" for result in results)
    print(f"\n{passed} lulus, {failed} gagal, {skipped} skip")
    if failed:
        print("SMOKE GAGAL")
        return 1
    print("SMOKE LULUS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
