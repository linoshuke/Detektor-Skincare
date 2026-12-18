from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from agent.llm.diagnostics import run_list_models, run_ping, status_report
from app.auth import AuthUser, require_admin
from app.config import get_settings
from app.db.models import LlmCall
from app.db.session import get_db
from app.services.rate_limit import RateLimitRule, check_and_increment, cleanup_old_buckets
from app.services.runtime_stores import api_runtime_stores

router = APIRouter(prefix="/admin", tags=["admin"])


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
            }
            for row in rows
        ]
    }
