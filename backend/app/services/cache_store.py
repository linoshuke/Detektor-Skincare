from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agent.cache import make_cache_key
from app.db.models import ExternalCache


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


class PostgresCacheStore:
    """DB-backed equivalent of agent.cache (same return shapes).

    Named PostgresCacheStore for plan consistency; implementation is portable
    across SQLAlchemy-supported DBs used by this project (Postgres/SQLite).
    """

    def __init__(self, engine):
        self.engine = engine

    def cache_key(self, url: str, params: dict[str, Any] | None = None) -> str:
        return make_cache_key(url, params)

    def get(self, key: str, max_age_s: int) -> tuple[dict[str, Any], dict[str, Any]] | None:
        with Session(self.engine) as session:
            row = session.get(ExternalCache, key)
            if not row:
                return None
            ts = float(row.ts)
            value = row.value
        age = time.time() - ts
        if age > max_age_s:
            return None
        if isinstance(value, str):
            value = json.loads(value)
        meta = {"from_cache": True, "fetched_at": _iso(ts), "cache_age_s": int(age)}
        return value, meta

    def set(self, key: str, value: dict[str, Any], fetched_at: float | None = None) -> dict[str, Any]:
        ts = fetched_at if fetched_at is not None else time.time()
        dialect = self.engine.dialect.name
        insert_fn = {"postgresql": pg_insert, "sqlite": sqlite_insert}.get(dialect)
        if insert_fn is not None:
            stmt = insert_fn(ExternalCache).values(key=key, ts=ts, value=value)
            stmt = stmt.on_conflict_do_update(
                index_elements=[ExternalCache.key],
                set_={"ts": stmt.excluded.ts, "value": stmt.excluded.value},
            )
            with Session(self.engine) as session:
                session.execute(stmt)
                session.commit()
            return {"from_cache": False, "fetched_at": _iso(ts), "cache_age_s": 0}

        # Generic fallback for other SQLAlchemy dialects.
        with Session(self.engine) as session:
            row = session.get(ExternalCache, key)
            if row is None:
                session.add(ExternalCache(key=key, ts=ts, value=value))
            else:
                row.ts = ts
                row.value = value
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = session.get(ExternalCache, key)
                row.ts = ts
                row.value = value
                session.commit()
        return {"from_cache": False, "fetched_at": _iso(ts), "cache_age_s": 0}
