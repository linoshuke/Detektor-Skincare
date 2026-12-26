from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from agent.llm.diagnostics import run_list_models, run_ping, status_report
from app.auth import AuthUser, _ensure_firebase_app, require_admin
from app.config import get_settings
from app.db.models import LlmCall
from app.db.session import get_db
from app.services.rate_limit import RateLimitRule, check_and_increment, cleanup_old_buckets
from app.services.runtime_stores import api_runtime_stores

router = APIRouter(prefix="/admin", tags=["admin"])
logger = logging.getLogger(__name__)

_PROVIDER_LABELS = {"password": "Email/Password", "google.com": "Google", "anonymous": "Anonymous"}


def _enforce_admin_llm_limit(db: Session, admin: AuthUser) -> None:
    cleanup_old_buckets(db)
    settings = get_settings()
    subject = f"user:{admin.uid}" if admin.uid else "anon"
    check_and_increment(
        db,
        subject=subject,
        rule=RateLimitRule(
            "admin_llm_per_minute",
            settings.rate_limit_admin_llm_per_minute,
            60,
        ),
    )


@router.get("/llm/status")
def llm_status(
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(require_admin),
) -> dict[str, Any]:
    _enforce_admin_llm_limit(db, admin)
    with api_runtime_stores(db):
        return status_report()


@router.post("/llm/ping")
def llm_ping(
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(require_admin),
) -> dict[str, Any]:
    _enforce_admin_llm_limit(db, admin)
    with api_runtime_stores(db):
        return run_ping()


@router.post("/llm/models")
def llm_models(
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(require_admin),
) -> dict[str, Any]:
    _enforce_admin_llm_limit(db, admin)
    with api_runtime_stores(db):
        return run_list_models()


@router.get("/llm/calls")
def llm_calls(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(require_admin),
) -> dict[str, Any]:
    _enforce_admin_llm_limit(db, admin)
    rows = db.scalars(select(LlmCall).order_by(LlmCall.ts.desc()).limit(limit)).all()
    return {
        "items": [
            {
                "id": row.id,
                "ts": float(row.ts),
                "day": row.day,
                "model": row.model,
                "kind": row.kind,
                "prompt_tokens": int(row.prompt_tokens or 0),
                "output_tokens": int(row.output_tokens or 0),
                "total_tokens": int(row.total_tokens or 0),
                "status": row.status,
                "latency_ms": row.latency_ms,
                "key_id": row.key_id,
                "retry_after_s": row.retry_after_s,
            }
            for row in rows
        ]
    }


@router.get("/users")
def admin_users(
    limit: int = Query(50, ge=1, le=100),
    page_token: str | None = Query(None),
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(require_admin),
) -> dict[str, Any]:
    cleanup_old_buckets(db)
    check_and_increment(
        db,
        subject=f"user:{admin.uid}" if admin.uid else "anon",
        rule=RateLimitRule("admin_users_per_minute", 20, 60),
    )
    _, firebase_auth, _ = _ensure_firebase_app(get_settings())
    try:
        page = firebase_auth.list_users(max_results=limit, page_token=page_token or None)
    except ValueError as exc:
        logger.warning("Firebase list_users rejected request", exc_info=True)
        raise HTTPException(status_code=400, detail="Invalid page token") from exc
    except Exception as exc:
        logger.exception("Firebase list_users failed")
        raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc
    return {
        "items": [
            {
                "uid": u.uid,
                "email": u.email,
                # shortcut: Firebase stores linked providers, not the provider of the last sign-in;
                # upgrade only if per-login provider tracking is added via ID token claims.
                "method": ", ".join(
                    _PROVIDER_LABELS.get(p.provider_id, p.provider_id)
                    for p in (u.provider_data or [])
                ) or "Unknown",
                "created_at_ms": u.user_metadata.creation_timestamp,
                "last_sign_in_at_ms": u.user_metadata.last_sign_in_timestamp,
            }
            for u in page.users
        ],
        "next_page_token": page.next_page_token,
    }
