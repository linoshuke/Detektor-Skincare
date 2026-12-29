from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.session import get_db
from app.routers.checks import CheckCreateRequest
from app.services import chats as chats_service
from app.services.inflight import inflight_guard
from app.services.rate_limit import enforce_api_limits, resolve_client_ip

router = APIRouter(prefix="/chats", tags=["chats"])


def _require_uid(user: AuthUser) -> str:
    if not user.uid:
        raise HTTPException(status_code=401, detail="Authentication required for chat")
    return user.uid


@router.post("", status_code=status.HTTP_201_CREATED)
def create_chat(
    payload: CheckCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    uid = _require_uid(user)
    settings = get_settings()
    subject = f"user:{uid}"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        session, check = chats_service.create_session_with_turn(
            db,
            user_id=uid,
            query=payload.query,
            user_data=payload.user_data.model_dump(exclude_none=True) if payload.user_data else None,
        )
        return {
            "session": chats_service.serialize_session(session),
            "turn": chats_service.serialize_turn(check, include_report=True),
        }


@router.get("")
def list_chats(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    items, has_more = chats_service.list_sessions(db, user_id=user.uid, limit=limit, offset=offset)
    return {
        "items": items,
        "limit": limit,
        "offset": offset,
        "next_offset": offset + len(items) if has_more else None,
    }


@router.get("/{session_id}")
def get_chat(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    session = chats_service.get_session(db, session_id, user_id=user.uid)
    return chats_service.get_session_detail(db, session)


@router.post("/{session_id}/messages", status_code=status.HTTP_201_CREATED)
def post_message(
    session_id: uuid.UUID,
    payload: CheckCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    uid = _require_uid(user)
    settings = get_settings()
    subject = f"user:{uid}"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        session = chats_service.get_session(db, session_id, user_id=uid)
        check = chats_service.create_turn(
            db,
            session_id=session.id,
            user_id=uid,
            query=payload.query,
            user_data=payload.user_data.model_dump(exclude_none=True) if payload.user_data else None,
        )
        db.refresh(session)
        return {
            "session": chats_service.serialize_session(session),
            "turn": chats_service.serialize_turn(check, include_report=True),
        }


@router.delete("/{session_id}")
def delete_chat(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    uid = _require_uid(user)
    enforce_api_limits(db, subject=f"user:{uid}", scope="general")
    session = chats_service.get_session(db, session_id, user_id=uid)
    deleted = chats_service.delete_session(db, session)
    return {
        "deleted": {"chat_sessions": 1, "checks": deleted["checks"], "check_events": deleted["check_events"]}
    }
