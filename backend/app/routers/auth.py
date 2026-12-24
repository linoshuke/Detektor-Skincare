from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import AuthUser, _verify_firebase_token, delete_firebase_user, get_current_user
from app.db.session import get_db
from app.services import user_data as user_data_service
from app.services.guest_claims import ensure_guest_active
from app.services.rate_limit import enforce_api_limits

router = APIRouter(tags=["auth"])


class GuestClaimRequest(BaseModel):
    guest_token: str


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
        "is_guest": user.is_guest,
        "claims": {
            k: v
            for k, v in (user.claims or {}).items()
            if k in {"admin", "role", "email", "user_id", "sub", "firebase", "local", "auth_required"}
        },
    }


@router.post("/auth/guest/claim")
def claim_guest_data(
    payload: GuestClaimRequest,
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if user.is_guest or not user.uid:
        raise HTTPException(status_code=403, detail="A verified account is required to claim guest data")
    enforce_api_limits(db, subject=f"user:{user.uid}", scope="general")

    guest = _verify_firebase_token(payload.guest_token)
    if guest.provider != "guest" or not guest.uid:
        raise HTTPException(status_code=403, detail="Guest token must belong to an anonymous Firebase user")
    if guest.uid == user.uid:
        return {
            "claimed": {"checks": 0, "chat_sessions": 0, "ocr_scans": 0},
            "guest_account_deleted": False,
        }
    counts = user_data_service.claim_guest_data(db, from_uid=guest.uid, to_uid=user.uid)
    deleted = delete_firebase_user(guest.uid)
    return {"claimed": counts, "guest_account_deleted": deleted}


@router.delete("/me/data")
def delete_my_data(
    user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not user.uid:
        raise HTTPException(status_code=401, detail="Authentication required to delete data")
    enforce_api_limits(db, subject=f"user:{user.uid}", scope="general")
    ensure_guest_active(db, user.uid)
    return {"deleted": user_data_service.delete_all_user_data(db, user_id=user.uid)}
