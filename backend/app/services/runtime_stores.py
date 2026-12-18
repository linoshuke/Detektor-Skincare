from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy.orm import Session

from agent.cache import configure_cache_store, reset_cache_store
from agent.llm.quota import configure_quota_store, reset_quota_store
from app.services.cache_store import PostgresCacheStore
from app.services.quota_store import PostgresQuotaStore


@contextmanager
def api_runtime_stores(db: Session):
    """Route agent cache/quota to the API DB for this request/context only.

    CLI/eval keep their local SQLite behavior because no override is configured
    outside this context manager.
    """
    engine = db.get_bind()
    if engine is None:
        yield
        return

    cache_token = configure_cache_store(PostgresCacheStore(engine))
    quota_token = configure_quota_store(PostgresQuotaStore(engine))
    try:
        yield
    finally:
        reset_cache_store(cache_token)
        reset_quota_store(quota_token)
