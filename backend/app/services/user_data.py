from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import ChatSession, Check, CheckEvent, ClaimedGuestUid, OcrScan
from app.services.guest_claims import lock_guest_uid

logger = logging.getLogger(__name__)


def claim_guest_data(db: Session, *, from_uid: str, to_uid: str) -> dict[str, int]:
    """Move all guest-owned rows to a registered account atomically; return row counts."""
    counts: dict[str, int] = {}
    try:
        lock_guest_uid(db, from_uid, exclusive=True)
        if db.get(ClaimedGuestUid, from_uid) is None:
            insert_stmt = (
                pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
            )
            db.execute(
                insert_stmt(ClaimedGuestUid)
                .values(guest_uid=from_uid, account_uid=to_uid)
                .on_conflict_do_nothing(index_elements=["guest_uid"])
            )
        for model in (Check, ChatSession, OcrScan):
            result = db.execute(
                update(model)
                .where(model.user_id == from_uid)
                .values(user_id=to_uid)
                .execution_options(synchronize_session=False)
            )
            counts[model.__tablename__] = int(result.rowcount or 0)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return counts


def delete_all_user_data(db: Session, *, user_id: str) -> dict[str, int]:
    """Hard-delete all data owned by one user; return deleted row/file counts."""
    settings = get_settings()
    upload_root = settings.ocr_upload_dir.resolve()
    scan_paths = list(
        db.scalars(
            select(OcrScan.storage_path).where(
                OcrScan.user_id == user_id, OcrScan.storage_path != ""
            )
        ).all()
    )

    check_ids = select(Check.id).where(Check.user_id == user_id)
    db.execute(update(Check).where(Check.context_check_id.in_(check_ids)).values(context_check_id=None))
    db.execute(update(OcrScan).where(OcrScan.check_id.in_(check_ids)).values(check_id=None))
    events = db.execute(
        delete(CheckEvent).where(CheckEvent.check_id.in_(check_ids)).execution_options(synchronize_session=False)
    ).rowcount
    scans = db.execute(
        delete(OcrScan).where(OcrScan.user_id == user_id).execution_options(synchronize_session=False)
    ).rowcount
    checks = db.execute(
        delete(Check).where(Check.user_id == user_id).execution_options(synchronize_session=False)
    ).rowcount
    sessions = db.execute(
        delete(ChatSession).where(ChatSession.user_id == user_id).execution_options(synchronize_session=False)
    ).rowcount
    db.commit()

    files_deleted = 0
    for raw_path in scan_paths:
        try:
            resolved = Path(raw_path).resolve()
            if not resolved.is_relative_to(upload_root):
                logger.warning("Skip OCR file outside upload dir: %s", raw_path)
                continue
            if resolved.is_file():
                resolved.unlink()
                files_deleted += 1
        except OSError:
            logger.warning("Failed to delete OCR upload: %s", raw_path, exc_info=True)

    return {
        "checks": int(checks or 0),
        "check_events": int(events or 0),
        "chat_sessions": int(sessions or 0),
        "ocr_scans": int(scans or 0),
        "ocr_files": files_deleted,
    }
