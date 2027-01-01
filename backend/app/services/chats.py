from __future__ import annotations

import logging
import threading
import uuid
import weakref
from contextlib import contextmanager
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from agent.conversation import apply_inherited_provenance, product_from_ref, product_from_report
from agent.narrative import narrative_fields
from agent.schemas import Product
from agent.tools.entities import extract_entities, has_specific_product, is_compare_request
from app.db.models import ChatSession, Check, CheckEvent, OcrScan
from app.errors import get_request_id, mark_error_logged
from app.services import checks as checks_service
from app.services.guest_claims import ensure_guest_active

logger = logging.getLogger(__name__)
_LOCK_NAMESPACE = 0x63686174
_SESSION_LOCKS: weakref.WeakValueDictionary[uuid.UUID, threading.Lock] = weakref.WeakValueDictionary()
_SESSION_LOCKS_GUARD = threading.Lock()


def _local_session_lock(session_id: uuid.UUID) -> threading.Lock:
    with _SESSION_LOCKS_GUARD:
        lock = _SESSION_LOCKS.get(session_id)
        if lock is None:
            lock = threading.Lock()
            _SESSION_LOCKS[session_id] = lock
        return lock


@contextmanager
def _serialized_session_turn(db: Session, session_id: uuid.UUID):
    local_lock = _local_session_lock(session_id)
    local_lock.acquire()
    lock_conn = None
    locked = False
    try:
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            lock_conn = bind.connect()
            lock_conn.execute(
                text("SELECT pg_advisory_lock(:namespace, hashtext(:session_id))"),
                {"namespace": _LOCK_NAMESPACE, "session_id": str(session_id)},
            )
            lock_conn.commit()
            locked = True
        yield
    finally:
        try:
            if lock_conn is not None and locked:
                try:
                    lock_conn.execute(
                        text("SELECT pg_advisory_unlock(:namespace, hashtext(:session_id))"),
                        {"namespace": _LOCK_NAMESPACE, "session_id": str(session_id)},
                    )
                    lock_conn.commit()
                except Exception:
                    lock_conn.invalidate()
                    raise
        finally:
            if lock_conn is not None:
                lock_conn.close()
            local_lock.release()


def _title_from_query(query: str) -> str:
    return " ".join((query or "").split())[:200]


def get_session(db: Session, session_id: uuid.UUID, *, user_id: str | None) -> ChatSession:
    """Chat sessions are strictly owner-scoped: no admin bypass."""
    session = db.get(ChatSession, session_id)
    if session is None or not user_id or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return session


def serialize_session(session: ChatSession, last_turn: dict[str, Any] | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(session.id),
        "title": session.title,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
    }
    if last_turn is not None:
        data["last_turn"] = last_turn
    return data


def serialize_turn(check: Check, *, include_report: bool = False) -> dict[str, Any]:
    reply, follow_ups = narrative_fields(check.report)
    data: dict[str, Any] = {
        "id": str(check.id),
        "session_id": str(check.session_id) if check.session_id else None,
        "context_check_id": str(check.context_check_id) if check.context_check_id else None,
        "status": check.status,
        "source": checks_service.check_source(check),
        "query": check.query,
        "intents": check.intents or [],
        "verdict": check.verdict,
        "missing_data": check.missing_data or [],
        "hitl": check.hitl,
        "error": check.error,
        "reply": reply,
        "follow_ups": follow_ups,
        "created_at": check.created_at.isoformat() if check.created_at else None,
        "updated_at": check.updated_at.isoformat() if check.updated_at else None,
        "completed_at": check.completed_at.isoformat() if check.completed_at else None,
    }
    if include_report:
        data["report"] = check.report
    return data


def list_sessions(
    db: Session, *, user_id: str | None, limit: int, offset: int
) -> tuple[list[dict[str, Any]], bool]:
    rows = list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
            .offset(offset)
            .limit(limit + 1)
        ).all()
    )
    sessions = rows[:limit]
    has_more = len(rows) > limit
    last_turns = _last_turns(db, [s.id for s in sessions])
    return [serialize_session(s, last_turns.get(s.id)) for s in sessions], has_more


def _last_turns(db: Session, session_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    if not session_ids:
        return {}
    ranked = (
        select(
            Check.id.label("check_id"),
            func.row_number()
            .over(
                partition_by=Check.session_id,
                order_by=(Check.created_at.desc(), Check.id.desc()),
            )
            .label("rn"),
        )
        .where(Check.session_id.in_(session_ids))
        .subquery()
    )
    checks = db.scalars(
        select(Check)
        .join(ranked, Check.id == ranked.c.check_id)
        .where(ranked.c.rn == 1)
    ).all()
    return {
        check.session_id: serialize_turn(check)
        for check in checks
        if check.session_id is not None
    }


def get_session_detail(db: Session, session: ChatSession) -> dict[str, Any]:
    checks = list(
        db.scalars(
            select(Check)
            .where(Check.session_id == session.id)
            .order_by(Check.created_at.asc(), Check.id.asc())
        ).all()
    )
    return {
        **serialize_session(session),
        "turns": [serialize_turn(check) for check in checks],
    }


def _active_product(
    db: Session, session_id: uuid.UUID
) -> tuple[Product | None, uuid.UUID | None]:
    """Most recent completed single-product check in this session."""
    rows = db.execute(
        select(Check.id, Check.report)
        .where(Check.session_id == session_id, Check.status == "completed")
        .order_by(Check.created_at.desc(), Check.id.desc())
    )
    try:
        for check_id, report in rows.yield_per(10):
            product = product_from_report(report)
            if product is not None:
                return product, check_id
    finally:
        rows.close()
    return None, None


def _same_product(left: Product | None, right: Product | None) -> bool:
    if left is None or right is None:
        return False
    if left.barcode and right.barcode:
        return left.barcode == right.barcode
    return (
        (left.brand or "").lower() == (right.brand or "").lower()
        and (left.name or "").lower() == (right.name or "").lower()
    )


def _pending_compare(db: Session, session_id: uuid.UUID) -> tuple[bool, Product | None]:
    """Whether the latest completed turn is still asking for a compare side."""
    latest_report = db.scalar(
        select(Check.report)
        .where(Check.session_id == session_id, Check.status == "completed")
        .order_by(Check.completed_at.desc(), Check.created_at.desc(), Check.id.desc())
        .limit(1)
    )
    report = latest_report if isinstance(latest_report, dict) else {}
    missing = report.get("missing_data") or []
    if not any(
        marker in missing
        for marker in ("compare_butuh_dua_produk", "compare_butuh_produk_pembanding")
    ):
        return False, None
    entities = report.get("entities") if isinstance(report.get("entities"), dict) else {}
    return True, product_from_ref(entities.get("compare_base_ref"))


def _start_turn(
    db: Session,
    *,
    session_id: uuid.UUID,
    user_id: str | None,
    query: str,
    user_data: dict[str, Any] | None = None,
) -> tuple[Check, Product | None, uuid.UUID | None, bool]:
    """Stage a running turn in the current transaction, without committing."""
    active_product, active_check_id = _active_product(db, session_id)
    fresh = extract_entities(query)
    specific = has_specific_product(query, fresh)
    compare_request = is_compare_request(query)
    pending_compare, pending_base = _pending_compare(db, session_id)
    # A pending compare only continues when the user names a product or repeats
    # a compare request; an unrelated follow-up ("cek halal") cancels it.
    if pending_compare and not (specific or compare_request):
        pending_compare, pending_base = False, None

    context_product, context_check_id = active_product, active_check_id
    if pending_compare:
        context_product = pending_base or active_product
        if context_product is not None and not _same_product(context_product, active_product):
            context_check_id = None
    elif specific:
        refs = fresh.get("compare_refs") or fresh.get("product_refs") or []
        # Compare with one new product needs the active product as side one.
        if not (compare_request and len(refs) <= 1):
            context_product, context_check_id = None, None
    check = Check(
        user_id=user_id,
        session_id=session_id,
        context_check_id=context_check_id,
        status="running",
        query=query,
        normalized_query=checks_service._normalize_query(query),
        intents=[],
        entities={},
        user_data=dict(user_data or {}),
        missing_data=[],
    )
    db.add(check)
    db.flush()
    checks_service.add_event(db, check, "check_created", {"user_data": dict(user_data or {})})
    db.execute(
        update(ChatSession)
        .where(ChatSession.id == session_id)
        .values(updated_at=checks_service.utcnow())
    )
    return check, context_product, context_check_id, pending_compare


def _run_turn_agent(
    db: Session,
    check: Check,
    *,
    context_product: Product | None,
    context_check_id: uuid.UUID | None,
    user_data: dict[str, Any] | None,
    pending_compare: bool = False,
) -> None:
    agent = checks_service._agent()
    try:
        kwargs: dict[str, Any] = {"query": check.query, "user_data": user_data}
        if context_product is not None:
            kwargs["context_product"] = context_product
            kwargs["context_check_id"] = str(context_check_id) if context_check_id else None
        if pending_compare:
            kwargs["pending_compare"] = True
        with checks_service.api_runtime_stores(db):
            report = agent.evaluate(**kwargs)
        if context_product is not None:
            apply_inherited_provenance(
                report,
                context_check_id=str(context_check_id) if context_check_id else None,
                product=context_product,
            )
        checks_service._apply_report(check, report)
        checks_service.add_event(
            db,
            check,
            "check_completed",
            {"status": check.status, "overall_risk": (report.verdict or {}).get("overall_risk")},
        )
        db.execute(
            update(ChatSession)
            .where(ChatSession.id == check.session_id)
            .values(updated_at=checks_service.utcnow())
        )
        db.commit()
        db.refresh(check)
    except Exception as exc:
        request_id = get_request_id()
        check_id = check.id
        session_id = check.session_id
        logger.exception(
            "Chat turn evaluation failed request_id=%s check_id=%s",
            request_id,
            check_id,
            extra={"check_id": str(check_id), "request_id": request_id},
        )
        db.rollback()
        check = db.get(Check, check_id)
        if check is not None:
            check.status = "failed"
            check.error = "Check evaluation failed"
            check.updated_at = checks_service.utcnow()
            checks_service.add_event(db, check, "check_failed", {"error": check.error})
            if session_id is not None:
                db.execute(
                    update(ChatSession)
                    .where(ChatSession.id == session_id)
                    .values(updated_at=checks_service.utcnow())
                )
            db.commit()
            db.refresh(check)
        mark_error_logged(exc)
        raise
    finally:
        agent.close()


def create_turn(
    db: Session,
    *,
    session_id: uuid.UUID,
    user_id: str | None,
    query: str,
    user_data: dict[str, Any] | None = None,
) -> Check:
    """Append one check (turn) to an existing chat session and run the agent."""
    with _serialized_session_turn(db, session_id):
        ensure_guest_active(db, user_id)
        check, context_product, context_check_id, pending_compare = _start_turn(
            db, session_id=session_id, user_id=user_id, query=query, user_data=user_data
        )
        db.commit()
        db.rollback()
        _run_turn_agent(
            db,
            check,
            context_product=context_product,
            context_check_id=context_check_id,
            user_data=user_data,
            pending_compare=pending_compare,
        )
    return check


def create_session_with_turn(
    db: Session,
    *,
    user_id: str | None,
    query: str,
    user_data: dict[str, Any] | None = None,
) -> tuple[ChatSession, Check]:
    """Create a session atomically with its first turn; no empty sessions exist."""
    ensure_guest_active(db, user_id)
    session = ChatSession(user_id=user_id, title=_title_from_query(query))
    db.add(session)
    db.flush()
    check, context_product, context_check_id, pending_compare = _start_turn(
        db, session_id=session.id, user_id=user_id, query=query, user_data=user_data
    )
    db.commit()
    db.rollback()
    _run_turn_agent(
        db,
        check,
        context_product=context_product,
        context_check_id=context_check_id,
        user_data=user_data,
        pending_compare=pending_compare,
    )
    db.refresh(session)
    return session, check


def delete_session(db: Session, session: ChatSession) -> dict[str, int]:
    """Hard-delete a chat session with all its turns and events in one transaction."""
    ensure_guest_active(db, session.user_id)
    check_ids = select(Check.id).where(Check.session_id == session.id)
    db.execute(update(Check).where(Check.context_check_id.in_(check_ids)).values(context_check_id=None))
    db.execute(update(OcrScan).where(OcrScan.check_id.in_(check_ids)).values(check_id=None))
    events = db.execute(
        delete(CheckEvent).where(CheckEvent.check_id.in_(check_ids)).execution_options(synchronize_session=False)
    ).rowcount
    checks = db.execute(
        delete(Check).where(Check.session_id == session.id).execution_options(synchronize_session=False)
    ).rowcount
    db.delete(session)
    db.commit()
    return {"checks": int(checks or 0), "check_events": int(events or 0)}
