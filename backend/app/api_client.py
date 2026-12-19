from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from agent.settings import LOGS_DIR


DEFAULT_API_URL = "http://127.0.0.1:8000"
SESSION_PATH = Path(LOGS_DIR) / "api_session.json"


@dataclass
class ApiSession:
    api_url: str
    id_token: str
    refresh_token: str | None = None
    uid: str | None = None
    email: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "api_url": self.api_url,
            "id_token": self.id_token,
            "refresh_token": self.refresh_token,
            "uid": self.uid,
            "email": self.email,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ApiSession":
        return cls(
            api_url=str(data.get("api_url") or DEFAULT_API_URL),
            id_token=str(data.get("id_token") or ""),
            refresh_token=data.get("refresh_token"),
            uid=data.get("uid"),
            email=data.get("email"),
        )


def save_session(session: ApiSession, path: Path = SESSION_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def load_session(path: Path = SESSION_PATH) -> ApiSession | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or not data.get("id_token"):
        return None
    return ApiSession.from_dict(data)


def clear_session(path: Path = SESSION_PATH) -> bool:
    if path.exists():
        path.unlink()
        return True
    return False


class ApiClient:
    def __init__(self, base_url: str, id_token: str | None = None, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.id_token = id_token
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.id_token:
            headers["Authorization"] = f"Bearer {self.id_token}"
        return headers

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        url = self.base_url + path
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.request(method, url, headers=self._headers(), **kwargs)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text}
        if resp.status_code >= 400:
            detail = data.get("detail") if isinstance(data, dict) else None
            raise RuntimeError(f"API {resp.status_code}: {detail or data}")
        if not isinstance(data, dict):
            return {"data": data}
        return data

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/healthz")

    def ready(self) -> dict[str, Any]:
        return self._request("GET", "/readyz")

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/me")

    def create_check(self, query: str, user_data: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("POST", "/api/v1/checks", json={"query": query, "user_data": user_data})

    def list_checks(self, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        if offset < 0:
            raise ValueError("offset must be non-negative")
        return self._request("GET", f"/api/v1/checks?limit={limit}&offset={offset}")

    def get_check(self, check_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/checks/{check_id}")

    def get_events(self, check_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/checks/{check_id}/events")

    def select_candidate(self, check_id: str, barcode: str) -> dict[str, Any]:
        return self._request("POST", f"/api/v1/checks/{check_id}/select-candidate", json={"selected_barcode": barcode})

    # Admin endpoints
    def admin_llm_status(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/admin/llm/status")

    def admin_llm_ping(self) -> dict[str, Any]:
        return self._request("POST", "/api/v1/admin/llm/ping", json={})

    def admin_llm_models(self) -> dict[str, Any]:
        return self._request("POST", "/api/v1/admin/llm/models", json={})

    def admin_llm_calls(self, limit: int = 50) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/admin/llm/calls?limit={limit}")


def firebase_login_email_password(*, api_key: str, email: str, password: str, timeout: float = 20.0) -> dict[str, Any]:
    # Firebase Identity Toolkit REST login (email/password). Client stores returned idToken.
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}"
    payload = {"email": email, "password": password, "returnSecureToken": True}
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(url, json=payload)
    try:
        data = resp.json() if resp.content else {}
    except Exception:
        data = {}
    if resp.status_code >= 400:
        msg = None
        if isinstance(data, dict):
            msg = ((data.get("error") or {}) if isinstance(data.get("error"), dict) else {}).get("message")
        raise RuntimeError(f"Firebase login failed: {msg or resp.status_code}")
    return data
