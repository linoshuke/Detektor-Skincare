from __future__ import annotations

from typing import Any

import pytest

from app import api_client
from app.api_client import ApiClient, firebase_login_email_password


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: Any = None, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.content = b"x" if payload is not None or text else b""

    def json(self) -> Any:
        return self._payload


def _fake_client(responses: list[tuple[int, Any, str]]):
    calls: list[dict[str, Any]] = []
    queue = list(responses)

    class FakeHttpClient:
        def __init__(self, timeout: float):
            self.timeout = timeout

        def __enter__(self) -> "FakeHttpClient":
            return self

        def __exit__(self, *args: Any) -> bool:
            return False

        def _take(self) -> FakeResponse:
            status, payload, text = queue.pop(0)
            return FakeResponse(status, payload, text)

        def request(self, method: str, url: str, headers: dict[str, str] | None = None, **kwargs: Any):
            calls.append({"kind": "request", "method": method, "url": url, "headers": headers or {}, **kwargs})
            return self._take()

        def post(self, url: str, **kwargs: Any):
            calls.append({"kind": "post", "url": url, **kwargs})
            return self._take()

    return FakeHttpClient, calls


def test_api_client_routes_and_auth_header(monkeypatch):
    responses = [
        (200, {"status": "ok"}, ""),
        (200, {"id": "c1", "status": "pending_hitl"}, ""),
        (200, {"items": []}, ""),
        (200, {"id": "c1", "status": "completed"}, ""),
    ]
    FakeHttpClient, calls = _fake_client(responses)
    monkeypatch.setattr(api_client.httpx, "Client", FakeHttpClient)

    client = ApiClient("http://api.test/", "tok")
    assert client.health() == {"status": "ok"}
    assert client.create_check("cek wardah", {"pao": "12M"})["id"] == "c1"
    assert client.get_events("c1") == {"items": []}
    assert client.select_candidate("c1", "111")["status"] == "completed"

    assert [c["url"] for c in calls] == [
        "http://api.test/healthz",
        "http://api.test/api/v1/checks",
        "http://api.test/api/v1/checks/c1/events",
        "http://api.test/api/v1/checks/c1/select-candidate",
    ]
    assert all(c["headers"]["Authorization"] == "Bearer tok" for c in calls)
    assert calls[1]["method"] == "POST"
    assert calls[1]["json"] == {"query": "cek wardah", "user_data": {"pao": "12M"}}
    assert calls[3]["json"] == {"selected_barcode": "111"}


def test_api_client_error_detail_and_non_dict_payload(monkeypatch):
    FakeHttpClient, _ = _fake_client([(429, {"detail": "rate limited"}, "")])
    monkeypatch.setattr(api_client.httpx, "Client", FakeHttpClient)

    with pytest.raises(RuntimeError, match="API 429: rate limited"):
        ApiClient("http://api.test", "tok").me()

    FakeHttpClient2, _ = _fake_client([(200, [1, 2], "")])
    monkeypatch.setattr(api_client.httpx, "Client", FakeHttpClient2)
    assert ApiClient("http://api.test").ready() == {"data": [1, 2]}


def test_firebase_login_email_password(monkeypatch):
    FakeHttpClient, calls = _fake_client(
        [(200, {"idToken": "id", "refreshToken": "ref", "localId": "u", "email": "e@x.com"}, "")]
    )
    monkeypatch.setattr(api_client.httpx, "Client", FakeHttpClient)

    data = firebase_login_email_password(api_key="key", email="e@x.com", password="pw")

    assert data["idToken"] == "id"
    assert calls[0]["kind"] == "post"
    assert "key=key" in calls[0]["url"]
    assert calls[0]["json"] == {"email": "e@x.com", "password": "pw", "returnSecureToken": True}


def test_firebase_login_error_is_readable(monkeypatch):
    FakeHttpClient, _ = _fake_client([(400, {"error": {"message": "INVALID_PASSWORD"}}, "")])
    monkeypatch.setattr(api_client.httpx, "Client", FakeHttpClient)

    with pytest.raises(RuntimeError, match="INVALID_PASSWORD"):
        firebase_login_email_password(api_key="key", email="e@x.com", password="bad")
