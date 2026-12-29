"""Offline pre-deploy gate for Render Free + Neon Free deployment."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent

RENDER_YAML = REPO_DIR / "render.yaml"
DOCKERFILE = BACKEND_DIR / "Dockerfile"
DOCKERIGNORE = BACKEND_DIR / ".dockerignore"
VERSIONS_DIR = BACKEND_DIR / "migrations" / "versions"
ALEMBIC_VERSION_NUM_MAX_LEN = 32

EXPECTED_ENV_VALUES = {
    "ENVIRONMENT": "production",
    "AUTH_REQUIRED": "true",
    "ALLOW_DEV_AUTH": "false",
    "MAX_INFLIGHT_GLOBAL": "2",
    "MAX_INFLIGHT_PER_USER": "1",
    "GEMINI_ENABLED": "1",
}
REQUIRED_SYNC_FALSE_KEYS = (
    "DATABASE_URL",
    "FIREBASE_PROJECT_ID",
    "FIREBASE_SERVICE_ACCOUNT_JSON",
    "CORS_ORIGINS",
    "HALAL_API_KEY",
    "USER_AGENT",
    "GEMINI_API_KEY",
    "GEMINI_API_KEY2",
    "GEMINI_API_KEY3",
)
FORBIDDEN_ENV_KEYS = ("FIREBASE_AUTH_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS")
SECRET_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD")
REQUIRED_DOCKERIGNORE = (".env", ".env.*", "firebase-adminsdk.json", "*service-account*.json")
SECRET_FILE_SUFFIXES = (".pem", ".key", ".p12")
REQUIRED_BUILD_INPUTS = (
    "alembic.ini",
    "uv.lock",
    "README.md",
    "pyproject.toml",
    "Dockerfile",
    ".dockerignore",
    "app/main.py",
    "migrations/env.py",
    "models/ingredient_clf.joblib",
    "models/intent_clf.joblib",
    "data/ingredients_kb.json",
    "data/bpom_cosmetics.jsonl.gz",
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _parse_env_vars(text: str) -> dict[str, dict[str, str]]:
    lines = text.splitlines()
    start = next((index for index, line in enumerate(lines) if line.strip() == "envVars:"), None)
    if start is None:
        raise ValueError("envVars section not found")
    indent = len(lines[start]) - len(lines[start].lstrip())
    env: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in lines[start + 1 :]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if len(line) - len(line.lstrip()) <= indent:
            break
        key_match = re.match(r"^\s*-\s*key:\s*(.+?)\s*$", line)
        if key_match:
            current = _unquote(key_match.group(1))
            env[current] = {}
            continue
        field_match = re.match(r"^\s*(value|sync):\s*(.+?)\s*$", line)
        if field_match and current is not None:
            env[current][field_match.group(1)] = _unquote(field_match.group(2))
    return env


def _is_secret_path(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if any(fragment in name for fragment in ("firebase-adminsdk", "service-account", "service_account")):
        return True
    return name.endswith(SECRET_FILE_SUFFIXES)


def check_git_secrets() -> Check:
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_DIR, capture_output=True, check=False
    )
    if tracked.returncode != 0:
        return Check("git-secrets", False, "git ls-files gagal dijalankan")
    paths = [part.decode("utf-8", "replace") for part in tracked.stdout.split(b"\0") if part]
    sensitive = sorted(path for path in paths if _is_secret_path(path))
    if sensitive:
        return Check("git-secrets", False, "file sensitif tracked: " + ", ".join(sensitive[:5]))

    unignored = []
    for rel in ("backend/.env", "backend/firebase-adminsdk.json"):
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "--", rel],
            cwd=REPO_DIR,
            capture_output=True,
            check=False,
        )
        if ignored.returncode != 0:
            unignored.append(rel)
    if unignored:
        return Check("git-secrets", False, "path tidak di-ignore: " + ", ".join(unignored))
    return Check(
        "git-secrets",
        True,
        f"{len(paths)} file tracked bersih; .env dan firebase-adminsdk.json ter-ignore",
    )


def check_dockerignore() -> Check:
    patterns = {
        line.strip()
        for line in _read(DOCKERIGNORE).splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    missing = [pattern for pattern in REQUIRED_DOCKERIGNORE if pattern not in patterns]
    if missing:
        return Check("dockerignore", False, "pola belum ada: " + ", ".join(missing))
    return Check("dockerignore", True, "kredensial dikecualikan dari build context")


def check_render_blueprint() -> Check:
    text = _read(RENDER_YAML)
    services = re.findall(r"^\s*-\s*type:\s*\S+", text, re.M)
    problems = []
    if len(services) != 1:
        problems.append(f"harus 1 service, ditemukan {len(services)}")
    required = (
        ("type web", r"^\s*-\s*type:\s*web\s*$"),
        ("runtime docker", r"^\s*runtime:\s*docker\s*$"),
        ("plan free", r"^\s*plan:\s*free\s*$"),
        ("region singapore", r"^\s*region:\s*singapore\s*$"),
        ("rootDir backend", r"^\s*rootDir:\s*backend\s*$"),
        ("dockerfilePath ./Dockerfile", r"^\s*dockerfilePath:\s*\./Dockerfile\s*$"),
        ("dockerContext .", r"^\s*dockerContext:\s*\.\s*$"),
        ("healthCheckPath /healthz", r"^\s*healthCheckPath:\s*/healthz\s*$"),
    )
    for label, pattern in required:
        if not re.search(pattern, text, re.M):
            problems.append(f"tidak ada {label}")
    for forbidden in ("preDeployCommand", "startCommand", "dockerCommand"):
        if re.search(rf"^\s*{forbidden}:", text, re.M):
            problems.append(f"{forbidden} tidak boleh dipakai")
    if problems:
        return Check("render-blueprint", False, "; ".join(problems))
    return Check("render-blueprint", True, "1 service Docker Free Singapore dengan health check /healthz")


def check_render_env() -> Check:
    env = _parse_env_vars(_read(RENDER_YAML))
    problems = []
    for key, expected in EXPECTED_ENV_VALUES.items():
        actual = env.get(key, {}).get("value")
        if actual != expected:
            problems.append(f"{key}={actual!r}, harus {expected!r}")
    for key in REQUIRED_SYNC_FALSE_KEYS:
        entry = env.get(key)
        if entry is None:
            problems.append(f"{key} tidak dideklarasikan")
        elif entry.get("sync") != "false" or "value" in entry:
            problems.append(f"{key} harus sync: false tanpa value")
    for key in FORBIDDEN_ENV_KEYS:
        if key in env:
            problems.append(f"{key} terlarang")
    for key, entry in env.items():
        if "value" in entry and any(marker in key.upper() for marker in SECRET_ENV_MARKERS):
            problems.append(f"{key} punya value inline")
    if problems:
        return Check("render-env", False, "; ".join(problems))
    return Check("render-env", True, f"{len(env)} env sesuai matriks; rahasia hanya sync: false")


def check_gemini_enabled() -> Check:
    env = _parse_env_vars(_read(RENDER_YAML))
    key_entry = env.get("GEMINI_API_KEY", {})
    problems = []
    if env.get("GEMINI_ENABLED", {}).get("value") != "1":
        problems.append("GEMINI_ENABLED bukan 1")
    if key_entry.get("sync") != "false" or "value" in key_entry:
        problems.append("GEMINI_API_KEY harus sync: false tanpa value")
    if problems:
        return Check("gemini-enabled", False, "; ".join(problems))
    return Check("gemini-enabled", True, "GEMINI_ENABLED=1; GEMINI_API_KEY diisi lewat Dashboard")


def check_production_fail_closed() -> Check:
    sys.path.insert(0, str(BACKEND_DIR))
    try:
        from app.config import Settings
    except Exception as exc:
        return Check("production-fail-closed", False, f"import app.config gagal: {exc}")

    base = {
        "_env_file": None,
        "environment": "production",
        "auth_required": True,
        "allow_dev_auth": False,
        "cors_origins": "https://app.example.test",
        "firebase_project_id": "demo-project",
        "firebase_service_account_json": '{"type":"service_account","project_id":"demo-project"}',
        "firebase_auth_emulator_host": "",
    }
    problems = []
    try:
        Settings(**base).validate_security()
    except Exception as exc:
        problems.append(f"config produksi valid ditolak: {exc}")

    invalid_cases = (
        ("tanpa Firebase", {"firebase_project_id": "", "firebase_service_account_json": ""}),
        ("AUTH_REQUIRED=false", {"auth_required": False}),
        ("ALLOW_DEV_AUTH=true", {"allow_dev_auth": True}),
        ("emulator host", {"firebase_auth_emulator_host": "127.0.0.1:9099"}),
        ("CORS wildcard", {"cors_origins": "*"}),
    )
    for label, override in invalid_cases:
        try:
            Settings(**(base | override)).validate_security()
        except RuntimeError:
            continue
        problems.append(f"{label} tidak ditolak")
    if problems:
        return Check("production-fail-closed", False, "; ".join(problems))
    return Check("production-fail-closed", True, "config valid lolos; 5 konfigurasi tidak aman ditolak")


def check_dockerfile() -> Check:
    text = _read(DOCKERFILE)
    workers = re.findall(r"--workers\s+(\d+)", text)
    problems = []
    if not workers or any(value != "1" for value in workers):
        problems.append("uvicorn harus --workers 1")
    checks = (
        ("host 0.0.0.0", r"--host\s+0\.0\.0\.0"),
        ("port ${PORT:-8000}", r"--port\s+\$\{PORT:-8000\}"),
        ("app.main:app", r"app\.main:app"),
        ("tesseract-ocr", r"tesseract-ocr"),
        ("uv sync --frozen --no-dev", r"uv sync --frozen --no-dev"),
        ("python:3.12-slim", r"FROM\s+python:3\.12-slim"),
    )
    for label, pattern in checks:
        if not re.search(pattern, text):
            problems.append(f"tidak ada {label}")
    if "--reload" in text:
        problems.append("--reload tidak boleh ada di image")
    if problems:
        return Check("dockerfile", False, "; ".join(problems))
    return Check("dockerfile", True, "1 worker, PORT dinamis, Tesseract, uv frozen/no-dev")


def check_build_inputs() -> Check:
    missing = [rel for rel in REQUIRED_BUILD_INPUTS if not (BACKEND_DIR / rel).is_file()]
    if missing:
        return Check("build-inputs", False, "file hilang: " + ", ".join(missing))
    return Check("build-inputs", True, f"{len(REQUIRED_BUILD_INPUTS)} input build tersedia")


def check_alembic_head() -> Check:
    revisions: set[str] = set()
    down_refs: list[str] = []
    for path in sorted(VERSIONS_DIR.glob("*.py")):
        text = _read(path)
        rev_match = re.search(
            r"^revision(?:\s*:\s*[^=]+)?\s*=\s*['\"]([^'\"]+)['\"]", text, re.M
        )
        if not rev_match:
            return Check("alembic-head", False, f"revision tidak ditemukan di {path.name}")
        revisions.add(rev_match.group(1))
        down_match = re.search(
            r"^down_revision(?:\s*:\s*[^=]+)?\s*=\s*(.+)$", text, re.M
        )
        if not down_match:
            return Check("alembic-head", False, f"down_revision tidak ditemukan di {path.name}")
        down_refs.extend(re.findall(r"['\"]([^'\"]+)['\"]", down_match.group(1)))
    if not revisions:
        return Check("alembic-head", False, "tidak ada file migrasi")
    too_long = sorted(rev for rev in revisions if len(rev) > ALEMBIC_VERSION_NUM_MAX_LEN)
    if too_long:
        return Check(
            "alembic-head",
            False,
            f"revision id > {ALEMBIC_VERSION_NUM_MAX_LEN} karakter: " + ", ".join(too_long),
        )
    dangling = sorted(set(down_refs) - revisions)
    if dangling:
        return Check("alembic-head", False, "down_revision menggantung: " + ", ".join(dangling))
    heads = sorted(revisions - set(down_refs))
    if len(heads) != 1:
        return Check("alembic-head", False, f"head harus 1, ditemukan: {', '.join(heads) or '-'}")
    return Check("alembic-head", True, f"head tunggal {heads[0]} ({len(revisions)} revisi)")


def _run(name: str, check) -> Check:
    try:
        return check()
    except Exception as exc:
        return Check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    specs = (
        ("git-secrets", check_git_secrets),
        ("dockerignore", check_dockerignore),
        ("render-blueprint", check_render_blueprint),
        ("render-env", check_render_env),
        ("gemini-enabled", check_gemini_enabled),
        ("production-fail-closed", check_production_fail_closed),
        ("dockerfile", check_dockerfile),
        ("build-inputs", check_build_inputs),
        ("alembic-head", check_alembic_head),
    )
    checks = [_run(name, check) for name, check in specs]
    for check in checks:
        print(f"{'PASS' if check.ok else 'FAIL'} {check.name}: {check.detail}")
    failed = [check for check in checks if not check.ok]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} check lulus")
    if failed:
        print("GATE GAGAL: " + ", ".join(check.name for check in failed))
        return 1
    print("GATE LULUS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
