from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import ClaimedGuestUid

# Fixed int4 namespace for guest-claim advisory locks (ASCII "gues").
_LOCK_NAMESPACE = 0x67756573


def is_guest_claimed(db: Session, uid: str | None) -> bool:
    if not uid:
        return False
    return db.get(ClaimedGuestUid, uid) is not None


def _is_postgres(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def lock_guest_uid(db: Session, uid: str | None, *, exclusive: bool) -> None:
    """Serialize claim against guest writes on PostgreSQL for the current transaction."""
    if not uid or not _is_postgres(db):
        return
    func_name = "pg_advisory_xact_lock" if exclusive else "pg_advisory_xact_lock_shared"
    db.execute(text(f"SELECT {func_name}(:namespace, hashtext(:uid))"), {
        "namespace": _LOCK_NAMESPACE,
        "uid": uid,
    })


def ensure_guest_active(db: Session, uid: str | None) -> None:
    """Guard a guest write inside the same transaction that commits the row.

    Must run after any earlier ``enforce_api_limits`` commit, and before
    inserting/updating guest-owned rows, so the xact lock spans the write.
    """
    if not uid:
        return
    lock_guest_uid(db, uid, exclusive=False)
    if is_guest_claimed(db, uid):
        raise HTTPException(status_code=401, detail="Guest session has already been claimed")
