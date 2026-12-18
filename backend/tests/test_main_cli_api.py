from __future__ import annotations

import json
import sys
from argparse import Namespace
from typing import Any

import pytest

import main
from app.api_client import ApiSession


class FakeApiClient:
    instances: list["FakeApiClient"] = []

    def __init__(self, api_url: str, id_token: str | None = None, timeout: float = 30.0):
        self.api_url = api_url
        self.id_token = id_token
        self.create_calls: list[dict[str, Any]] = []
        self.select_calls: list[tuple[str, str]] = []
        FakeApiClient.instances.append(self)

    def me(self):
        return {"uid": "u", "is_admin": True, "api_url": self.api_url}

    def health(self):
        return {"status": "ok", "api_url": self.api_url}

    def ready(self):
        return {"ready": True, "api_url": self.api_url}

    def get_check(self, check_id: str):
        return {"id": check_id, "api_url": self.api_url}

    def create_check(self, query: str, user_data: dict[str, Any] | None = None):
        self.create_calls.append({"query": query, "user_data": user_data})
        return {
            "id": "c1",
            "status": "pending_hitl",
            "hitl": {
                "status": "pending",
                "candidates": [
                    {"index": 1, "name": "A", "brand": "B", "barcode": "111"},
                    {"index": 2, "name": "C", "brand": "D", "barcode": "222"},
                ],
            },
        }

    def select_candidate(self, check_id: str, barcode: str):
        self.select_calls.append((check_id, barcode))
        return {"id": check_id, "status": "completed", "verdict": {"overall_risk": "low"}}

    def admin_llm_status(self):
        return {"config": {"model": "test"}}

    def admin_llm_ping(self):
        return {"result": {"status": "ok"}}

    def admin_llm_models(self):
        return {"result": {"status": "ok", "models": 2}}

    def admin_llm_calls(self, limit: int = 50):
        return {"limit": limit, "items": []}


@pytest.fixture(autouse=True)
def _reset_fake_client():
    FakeApiClient.instances.clear()


def _session() -> ApiSession:
    return ApiSession(api_url="http://session.test", id_token="sess-token", uid="u", email="e@x.com")


def test_auth_login_saves_session_and_uses_token(monkeypatch, capsys):
    monkeypatch.setattr(main, "load_session", lambda: None)
    saved: list[ApiSession] = []
    monkeypatch.setattr(main, "save_session", lambda session: saved.append(session))
    monkeypatch.setattr(
        main,
        "firebase_login_email_password",
        lambda **kwargs: {"idToken": "id-token", "refreshToken": "ref", "localId": "uid", "email": "e@x.com"},
    )
    monkeypatch.setattr(main, "ApiClient", FakeApiClient)

    code = main._handle_auth(
        ["login", "--api-url", "http://api.test/", "--firebase-api-key", "k", "--email", "e@x.com", "--password", "pw"]
    )
    out = json.loads(capsys.readouterr().out)

    assert code == 0
    assert len(saved) == 1
    assert saved[0].api_url == "http://api.test"
    assert saved[0].id_token == "id-token"
    assert out["ok"] is True
    assert FakeApiClient.instances[-1].id_token == "id-token"
    assert out["me"]["uid"] == "u"


def test_auth_whoami_and_logout(monkeypatch, capsys):
    monkeypatch.setattr(main, "load_session", lambda: _session())
    monkeypatch.setattr(main, "ApiClient", FakeApiClient)
    assert main._handle_auth(["whoami"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["session"]["has_token"] is True
    assert out["me"]["uid"] == "u"

    monkeypatch.setattr(main, "load_session", lambda: None)
    assert main._handle_auth(["whoami"]) == 1
    assert "No local API session" in capsys.readouterr().out

    removed: list[bool] = []
    monkeypatch.setattr(main, "clear_session", lambda: removed.append(True) or True)
    assert main._handle_auth(["logout"]) == 0
    assert json.loads(capsys.readouterr().out)["removed"] is True
    assert removed == [True]


def test_api_commands_use_session_url(monkeypatch, capsys):
    monkeypatch.setattr(main, "load_session", lambda: _session())
    monkeypatch.setattr(main, "ApiClient", FakeApiClient)

    assert main._handle_api(["health"]) == 0
    assert json.loads(capsys.readouterr().out)["api_url"] == "http://session.test"
    assert main._handle_api(["ready"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"] is True
    assert main._handle_api(["get-check", "c9"]) == 0
    assert json.loads(capsys.readouterr().out)["id"] == "c9"
    assert all(c.api_url == "http://session.test" for c in FakeApiClient.instances)


def test_admin_commands(monkeypatch, capsys):
    monkeypatch.setattr(main, "load_session", lambda: _session())
    monkeypatch.setattr(main, "ApiClient", FakeApiClient)

    assert main._handle_admin(["llm-status"]) == 0
    assert json.loads(capsys.readouterr().out)["config"]["model"] == "test"
    assert main._handle_admin(["llm-ping"]) == 0
    assert json.loads(capsys.readouterr().out)["result"]["status"] == "ok"
    assert main._handle_admin(["llm-models"]) == 0
    assert json.loads(capsys.readouterr().out)["result"]["models"] == 2
    assert main._handle_admin(["llm-calls", "--limit", "7"]) == 0
    assert json.loads(capsys.readouterr().out)["limit"] == 7
    assert all(c.id_token == "sess-token" for c in FakeApiClient.instances)


def test_run_via_api_resumes_hitl_selection(monkeypatch):
    monkeypatch.setattr(main, "load_session", lambda: _session())
    monkeypatch.setattr(main, "ApiClient", FakeApiClient)
    args = Namespace(api_url=None, api_token=None, select=2)

    result = main._run_via_api(args, "cek wardah", None)

    assert result["status"] == "completed"
    client = FakeApiClient.instances[-1]
    assert client.create_calls == [{"query": "cek wardah", "user_data": None}]
    assert client.select_calls == [("c1", "222")]


def test_main_dispatches_api_subcommand(monkeypatch):
    called: list[list[str]] = []
    monkeypatch.setattr(main, "_handle_api", lambda argv: called.append(argv) or 7)
    monkeypatch.setattr(sys, "argv", ["main.py", "api", "health"])

    with pytest.raises(SystemExit) as exc:
        main.main()
    assert exc.value.code == 7
    assert called == [["health"]]
