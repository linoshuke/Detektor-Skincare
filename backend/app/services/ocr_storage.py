from __future__ import annotations

import hashlib
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import OcrScan

logger = logging.getLogger(__name__)

WIB = ZoneInfo("Asia/Jakarta")
_ORPHAN_RETENTION_DAYS = 7
_CLEANUP_LOCK = threading.Lock()
_LAST_CLEANUP = 0.0


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(now: datetime | None) -> datetime:
    now = now or utcnow()
    return now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now


def day_window(now: datetime | None = None) -> tuple[datetime, datetime]:
    """Return [start, end) UTC bounds of the current WIB calendar day."""
    local = _aware(now).astimezone(WIB)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def count_uploads(db: Session, *, user_id: str, now: datetime | None = None) -> int:
    start, end = day_window(now)
    total = db.scalar(
        select(func.count())
        .select_from(OcrScan)
        .where(OcrScan.user_id == user_id, OcrScan.created_at >= start, OcrScan.created_at < end)
    )
    return int(total or 0)


def quota_error(limit: int, now: datetime | None = None) -> HTTPException:
    now = _aware(now)
    _, end = day_window(now)
    retry_after = max(1, int((end - now).total_seconds()))
    return HTTPException(
        status_code=429,
        detail=f"Batas upload foto harian tercapai ({limit}/hari). Coba lagi setelah 00:00 WIB.",
        headers={"Retry-After": str(retry_after)},
    )


def get_upload_quota(
    db: Session, *, user_id: str, limit: int, now: datetime | None = None
) -> dict[str, object]:
    _, end = day_window(now)
    used = count_uploads(db, user_id=user_id, now=now)
    return {
        "limit": limit,
        "used": used,
        "remaining": max(0, limit - used) if limit > 0 else None,
        "reset_at": end.isoformat(),
    }


def ensure_upload_allowed(
    db: Session, *, user_id: str, limit: int, now: datetime | None = None
) -> None:
    if limit <= 0:
        return
    if count_uploads(db, user_id=user_id, now=now) >= limit:
        raise quota_error(limit, now)


def lock_and_check_upload(
    db: Session, *, user_id: str, limit: int, now: datetime | None = None
) -> None:
    """Strict final check; call in the same transaction as the OcrScan insert."""
    if limit <= 0:
        return
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        key = int.from_bytes(
            hashlib.sha256(f"ocr_upload:{user_id}".encode()).digest()[:8], "big", signed=True
        )
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
    ensure_upload_allowed(db, user_id=user_id, limit=limit, now=now)


def _unlink_within_upload_root(raw_path: str, upload_root: Path) -> bool:
    if not raw_path:
        return False
    try:
        resolved = Path(raw_path).resolve()
        if not resolved.is_relative_to(upload_root):
            logger.warning("Skip OCR file outside upload dir: %s", raw_path)
            return False
        if resolved.is_file():
            resolved.unlink()
            return True
    except OSError:
        logger.warning("Failed to delete OCR upload: %s", raw_path, exc_info=True)
    return False


def cleanup_ocr_files(
    db: Session,
    *,
    now: datetime | None = None,
    retention_days: int | None = None,
) -> dict[str, int]:
    """Drop old OCR files (keep extracted text) and prune unlinked old scans."""
    now = _aware(now)
    settings = get_settings()
    upload_root = settings.ocr_upload_dir.resolve()
    retention = settings.ocr_file_retention_days if retention_days is None else retention_days
    files_deleted = 0
    files_expired = 0
    orphans_deleted = 0
    try:
        if retention > 0:
            cutoff = now - timedelta(days=retention)
            expired = list(
                db.scalars(
                    select(OcrScan).where(OcrScan.created_at < cutoff, OcrScan.storage_path != "")
                ).all()
            )
            for scan in expired:
                if _unlink_within_upload_root(scan.storage_path, upload_root):
                    files_deleted += 1
                scan.storage_path = ""
                files_expired += 1
        orphan_cutoff = now - timedelta(days=_ORPHAN_RETENTION_DAYS)
        orphans = list(
            db.scalars(
                select(OcrScan).where(OcrScan.check_id.is_(None), OcrScan.created_at < orphan_cutoff)
            ).all()
        )
        for scan in orphans:
            if _unlink_within_upload_root(scan.storage_path, upload_root):
                files_deleted += 1
            db.delete(scan)
            orphans_deleted += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {
        "files_expired": files_expired,
        "orphans_deleted": orphans_deleted,
        "files_deleted": files_deleted,
    }


def maybe_cleanup_ocr_files(db: Session) -> None:
    """Run retention at most once per 24h per process; never break uploads."""
    global _LAST_CLEANUP
    now = time.monotonic()
    with _CLEANUP_LOCK:
        if now - _LAST_CLEANUP < 86400:
            return
        try:
            cleanup_ocr_files(db)
        except Exception:
            logger.warning("OCR retention cleanup failed", exc_info=True)
            return
        _LAST_CLEANUP = now
