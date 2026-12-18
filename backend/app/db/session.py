from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_engines: dict[str, object] = {}
_sessionmakers: dict[str, sessionmaker] = {}


def get_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.database_url
    engine = _engines.get(url)
    if engine is None:
        kwargs: dict[str, object] = {"pool_pre_ping": True, "future": True}
        if url.startswith("postgresql"):
            # Default 5+10 is smaller than the API's global inflight cap and
            # leaves no room for the cache/quota stores' short sessions.
            kwargs.update(
                pool_size=settings.max_inflight_global,
                max_overflow=settings.max_inflight_global,
                pool_timeout=30,
            )
        engine = create_engine(url, **kwargs)
        _engines[url] = engine
    return engine


def get_sessionmaker(database_url: str | None = None) -> sessionmaker:
    settings = get_settings()
    url = database_url or settings.database_url
    sm = _sessionmakers.get(url)
    if sm is None:
        sm = sessionmaker(bind=get_engine(url), autoflush=False, autocommit=False, class_=Session)
        _sessionmakers[url] = sm
    return sm


def get_db() -> Generator[Session, None, None]:
    session_local = get_sessionmaker()
    db = session_local()
    try:
        yield db
    finally:
        db.close()
