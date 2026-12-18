from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from agent.settings import CACHE_DB_PATH

CACHE_DB = Path(CACHE_DB_PATH)
CACHE_DB.parent.mkdir(parents=True, exist_ok=True)

_CACHE_STORE: ContextVar[Any | None] = ContextVar("skincare_cache_store", default=None)


def configure_cache_store(store: Any | None):
    """Set cache store for current context; returns reset token."""
    return _CACHE_STORE.set(store)


def reset_cache_store(token) -> None:
    _CACHE_STORE.reset(token)


def get_cache_store() -> Any | None:
    return _CACHE_STORE.get()


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def cache_get(key: str, max_age_s: int, db_path: Path | None = None) -> Optional[tuple[dict[str, Any], dict[str, Any]]]:
    """Return ``(value, meta)`` for a fresh cache entry."""
    store = _CACHE_STORE.get()
    if store is not None and db_path is None:
        return store.get(key, max_age_s=max_age_s)

    path = Path(db_path) if db_path else CACHE_DB
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, ts REAL, value TEXT)")
        row = con.execute("SELECT ts, value FROM cache WHERE key=?", (key,)).fetchone()
    finally:
        con.close()
    if not row:
        return None
    ts, value = row
    age = time.time() - ts
    if age > max_age_s:
        return None
    meta = {
        "from_cache": True,
        "fetched_at": _iso(ts),
        "cache_age_s": int(age),
    }
    return json.loads(value), meta


def cache_set(key: str, value: dict[str, Any], fetched_at: Optional[float] = None, db_path: Path | None = None) -> dict[str, Any]:
    store = _CACHE_STORE.get()
    if store is not None and db_path is None:
        return store.set(key, value, fetched_at=fetched_at)

    ts = fetched_at if fetched_at is not None else time.time()
    path = Path(db_path) if db_path else CACHE_DB
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, ts REAL, value TEXT)")
        con.execute(
            "INSERT OR REPLACE INTO cache(key, ts, value) VALUES (?,?,?)",
            (key, ts, json.dumps(value, ensure_ascii=False)),
        )
        con.commit()
    finally:
        con.close()
    return {"from_cache": False, "fetched_at": _iso(ts), "cache_age_s": 0}


def hash_cache_key(raw: str) -> str:
    """Fixed-length key so long OBF queries cannot overflow Postgres varchar."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def make_cache_key(url: str, params: dict[str, Any] | None = None) -> str:
    raw = url + "|" + json.dumps(params or {}, sort_keys=True, ensure_ascii=False)
    return hash_cache_key(raw)


def cache_key(url: str, params: dict[str, Any] | None = None) -> str:
    store = _CACHE_STORE.get()
    if store is not None and hasattr(store, "cache_key"):
        return store.cache_key(url, params)
    return make_cache_key(url, params)
