from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from agent.conversation import apply_inherited_provenance, product_from_report
from agent.narrative import narrative_fields
from agent.schemas import Product
from agent.tools.entities import extract_entities, has_specific_product
from app.db.models import ChatSession, Check, CheckEvent, OcrScan
from app.services import checks as checks_service
from app.services.guest_claims import ensure_guest_active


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
    ranked = select(Check).where(Check.session_id.in_(session_ids)).order_by(
        Check.created_at.desc(), Check.id.desc()
    )
    latest: dict[uuid.UUID, Check] = {}
    for check in db.scalars(ranked).all():
        if check.session_id not in latest:
            latest[check.session_id] = check
    return {sid: serialize_turn(check) for sid, check in latest.items()}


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
    checks = list(
        db.scalars(
            select(Check)
            .where(Check.session_id == session_id, Check.status == "completed")
            .order_by(Check.created_at.desc(), Check.id.desc())
        ).all()
    )
    for check in checks:
        product = product_from_report(check.report)
        if product is not None:
            return product, check.id
    return None, None


def _start_turn(
    db: Session,
    *,
    session_id: uuid.UUID,
    user_id: str | None,
    query: str,
    user_data: dict[str, Any] | None = None,
) -> tuple[Check, Product | None, uuid.UUID | None]:
    """Stage a running turn in the current transaction, without committing."""
    context_product, context_check_id = _active_product(db, session_id)
    if has_specific_product(query, extract_entities(query)):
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
    return check, context_product, context_check_id


def _run_turn_agent(
    db: Session,
    check: Check,
    *,
    context_product: Product | None,
    context_check_id: uuid.UUID | None,
    user_data: dict[str, Any] | None,
) -> None:
    agent = checks_service._agent()
    try:
        kwargs: dict[str, Any] = {"query": check.query, "user_data": user_data}
        if context_product is not None:
            kwargs["context_product"] = context_product
            kwargs["context_check_id"] = str(context_check_id) if context_check_id else None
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
    except Exception:
        checks_service.logger.exception("Chat turn evaluation failed", extra={"check_id": str(check.id)})
        check.status = "failed"
        check.error = "Check evaluation failed"
        check.updated_at = checks_service.utcnow()
        checks_service.add_event(db, check, "check_failed", {"error": check.error})
        db.execute(
            update(ChatSession)
            .where(ChatSession.id == check.session_id)
            .values(updated_at=checks_service.utcnow())
        )
        db.commit()
        db.refresh(check)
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
    ensure_guest_active(db, user_id)
    check, context_product, context_check_id = _start_turn(
        db, session_id=session_id, user_id=user_id, query=query, user_data=user_data
    )
    db.commit()
    db.refresh(check)
    db.rollback()
    _run_turn_agent(
        db,
        check,
        context_product=context_product,
        context_check_id=context_check_id,
        user_data=user_data,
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
    check, context_product, context_check_id = _start_turn(
        db, session_id=session.id, user_id=user_id, query=query, user_data=user_data
    )
    db.commit()
    db.refresh(session)
    db.refresh(check)
    db.rollback()
    _run_turn_agent(
        db,
        check,
        context_product=context_product,
        context_check_id=context_check_id,
        user_data=user_data,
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
