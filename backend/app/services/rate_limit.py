from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import RateLimitBucket

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitRule:
    scope: str
    limit: int
    window_seconds: int


_CLEANUP_LOCK = threading.Lock()
_LAST_CLEANUP = 0.0


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _window_start(now: datetime, window_seconds: int) -> datetime:
    epoch = int(now.timestamp())
    start_epoch = epoch - (epoch % window_seconds)
    return datetime.fromtimestamp(start_epoch, tz=timezone.utc)


def _retry_after_seconds(now: datetime, window_start: datetime, window_seconds: int) -> int:
    end = window_start + timedelta(seconds=window_seconds)
    return max(1, int((end - now).total_seconds()))


def cleanup_old_buckets(db: Session) -> None:
    """Opportunistically prune buckets older than the longest window (hourly)."""
    global _LAST_CLEANUP
    now = time.monotonic()
    with _CLEANUP_LOCK:
        if now - _LAST_CLEANUP < 3600:
            return
        cutoff = _utcnow() - timedelta(days=2)
        try:
            db.execute(delete(RateLimitBucket).where(RateLimitBucket.window_start < cutoff))
            db.commit()
        except Exception:
            db.rollback()  # cleanup must never break a request
            logger.warning("Rate limit bucket cleanup failed", exc_info=True)
            return
        _LAST_CLEANUP = now


def check_and_increment(
    db: Session,
    *,
    subject: str,
    rule: RateLimitRule,
    now: datetime | None = None,
    commit: bool = True,
) -> None:
    if rule.limit <= 0:
        return
    now = now or _utcnow()
    window_start = _window_start(now, rule.window_seconds)

    for attempt in range(3):
        try:
            with db.begin_nested():
                stmt = select(RateLimitBucket).where(
                    RateLimitBucket.subject == subject,
                    RateLimitBucket.scope == rule.scope,
                    RateLimitBucket.window_start == window_start,
                )
                bind = db.get_bind()
                dialect = bind.dialect.name if bind is not None else ""
                if dialect != "sqlite":
                    stmt = stmt.with_for_update()
                row = db.execute(stmt).scalar_one_or_none()

                if row is None:
                    db.add(
                        RateLimitBucket(
                            subject=subject,
                            scope=rule.scope,
                            window_start=window_start,
                            window_seconds=rule.window_seconds,
                            count=1,
                            updated_at=now,
                        )
                    )
                    db.flush()
                else:
                    if int(row.count) >= rule.limit:
                        retry_after = _retry_after_seconds(now, window_start, rule.window_seconds)
                        raise HTTPException(
                            status_code=429,
                            detail=f"Rate limit exceeded for {rule.scope}",
                            headers={"Retry-After": str(retry_after)},
                        )
                    row.count = int(row.count) + 1
                    row.updated_at = now
            if commit:
                db.commit()
            return
        except IntegrityError:
            if attempt == 2:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit check conflict for {rule.scope}; please retry",
                    headers={"Retry-After": "1"},
                )
            continue  # unique race on insert; retry inside a fresh savepoint


def resolve_client_ip(request: Request, *, trusted_proxy_hops: int) -> str:
    peer = request.client.host if request.client else "unknown"
    if trusted_proxy_hops <= 0:
        return peer
    forwarded = [
        part.strip()
        for part in request.headers.get("x-forwarded-for", "").split(",")
        if part.strip()
    ]
    if len(forwarded) >= trusted_proxy_hops:
        return forwarded[-trusted_proxy_hops]
    return peer


def enforce_api_limits(
    db: Session,
    *,
    subject: str,
    scope: str,
    client_ip: str | None = None,
) -> None:
    cleanup_old_buckets(db)
    settings = get_settings()
    rules: list[tuple[str, RateLimitRule]] = [
        (subject, RateLimitRule("general_per_minute", settings.rate_limit_general_per_minute, 60))
    ]
    if scope == "run":
        rules.extend(
            [
                (subject, RateLimitRule("run_per_minute", settings.rate_limit_run_per_minute, 60)),
                (subject, RateLimitRule("run_per_hour", settings.rate_limit_run_per_hour, 3600)),
                (subject, RateLimitRule("run_per_day", settings.rate_limit_run_per_day, 86400)),
                (
                    "global",
                    RateLimitRule(
                        "run_global_per_minute", settings.rate_limit_run_global_per_minute, 60
                    ),
                ),
            ]
        )
        if client_ip:
            ip_subject = f"ip:{client_ip}"
            rules.extend(
                [
                    (
                        ip_subject,
                        RateLimitRule(
                            "run_ip_per_minute", settings.rate_limit_run_ip_per_minute, 60
                        ),
                    ),
                    (
                        ip_subject,
                        RateLimitRule(
                            "run_ip_per_hour", settings.rate_limit_run_ip_per_hour, 3600
                        ),
                    ),
                    (
                        ip_subject,
                        RateLimitRule(
                            "run_ip_per_day", settings.rate_limit_run_ip_per_day, 86400
                        ),
                    ),
                ]
            )
    # Wrap all rule checks in a single savepoint so a rejection on run_per_minute
    # rolls back earlier increments from this request.
    with db.begin_nested():
        for rule_subject, rule in rules:
            check_and_increment(db, subject=rule_subject, rule=rule, commit=False)
    db.commit()
