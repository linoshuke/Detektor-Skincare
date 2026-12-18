from __future__ import annotations

import json
from pathlib import Path

from app.api_client import ApiSession, clear_session, load_session, save_session


def test_api_session_roundtrip(tmp_path: Path, monkeypatch):
    path = tmp_path / "session.json"
    session = ApiSession(api_url="http://api.test", id_token="tok", uid="u", email="e@x.com")
    save_session(session, path)
    assert load_session(path) == session
    assert clear_session(path) is True
    assert load_session(path) is None


def test_api_session_bad_file(tmp_path: Path):
    path = tmp_path / "session.json"
    path.write_text("not json", encoding="utf-8")
    assert load_session(path) is None
