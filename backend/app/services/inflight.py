from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

from fastapi import HTTPException

# Inflight limiter remains process-local; request quotas are DB-backed.
_RATE_LOCK = threading.Lock()
_INFLIGHT: dict[str, int] = {}
_GLOBAL_INFLIGHT = 0


def acquire_inflight(key: str, per_user_limit: int, global_limit: int) -> None:
    global _GLOBAL_INFLIGHT
    with _RATE_LOCK:
        current = _INFLIGHT.get(key, 0)
        if _GLOBAL_INFLIGHT >= global_limit or current >= per_user_limit:
            raise HTTPException(
                status_code=429,
                detail="Too many concurrent requests",
                headers={"Retry-After": "1"},
            )
        _INFLIGHT[key] = current + 1
        _GLOBAL_INFLIGHT += 1


def release_inflight(key: str) -> None:
    global _GLOBAL_INFLIGHT
    with _RATE_LOCK:
        current = _INFLIGHT.get(key, 0)
        if current <= 1:
            _INFLIGHT.pop(key, None)
        else:
            _INFLIGHT[key] = current - 1
        _GLOBAL_INFLIGHT = max(0, _GLOBAL_INFLIGHT - 1)


@contextmanager
def inflight_guard(key: str, per_user_limit: int, global_limit: int) -> Iterator[None]:
    acquire_inflight(key, per_user_limit, global_limit)
    try:
        yield
    finally:
        release_inflight(key)
