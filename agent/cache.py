from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

CACHE_DB = Path("data/cache/http_cache.db")
CACHE_DB.parent.mkdir(parents=True, exist_ok=True)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def cache_get(key: str, max_age_s: int) -> Optional[tuple[dict[str, Any], dict[str, Any]]]:
    """Return ``(value, meta)`` for a fresh cache entry.

    ``meta`` contains the original fetch timestamp (not "now") so evidence can
    report provenance honestly even when a response is served from cache.
    """
    con = sqlite3.connect(CACHE_DB)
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


def cache_set(key: str, value: dict[str, Any], fetched_at: Optional[float] = None) -> dict[str, Any]:
    ts = fetched_at if fetched_at is not None else time.time()
    con = sqlite3.connect(CACHE_DB)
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


def cache_key(url: str, params: dict[str, Any] | None = None) -> str:
    return url + "|" + json.dumps(params or {}, sort_keys=True)
