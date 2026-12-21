from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import AuthUser, get_current_user
from app.db.session import get_db
from app.services.rate_limit import enforce_api_limits

router = APIRouter(tags=["auth"])


@router.get("/me")
def me(
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    enforce_api_limits(db, subject=f"user:{user.uid}" if user.uid else "anon", scope="general")
    return {
        "uid": user.uid,
        "email": user.email,
        "email_verified": user.email_verified,
        "is_admin": user.is_admin,
        "claims": {
            k: v
            for k, v in (user.claims or {}).items()
            if k in {"admin", "role", "email", "user_id", "sub", "firebase", "local", "auth_required"}
        },
    }
