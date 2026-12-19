from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.auth import AuthUser, get_current_user

router = APIRouter(tags=["auth"])


@router.get("/me")
def me(user: AuthUser = Depends(get_current_user)) -> dict[str, Any]:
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
