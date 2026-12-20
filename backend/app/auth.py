from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header, HTTPException

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class AuthUser:
    uid: str
    email: str | None = None
    email_verified: bool = False
    claims: dict[str, Any] | None = None
    is_admin: bool = False


_FIREBASE_INIT_LOCK = threading.Lock()


def _is_admin_claims(claims: dict[str, Any] | None) -> bool:
    claims = claims or {}
    return bool(claims.get("admin") is True or claims.get("role") == "admin")


def _export_firebase_emulator_host(settings) -> None:
    """Propagate the .env emulator setting to the Admin SDK (development only)."""
    host = settings.firebase_auth_emulator_host.strip() if settings.firebase_auth_emulator_host else ""
    if settings.is_dev() and host:
        os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = host


def _firebase_credential(raw: str, credentials):
    """Accept either a service-account JSON string or a path to one."""
    raw = raw.strip()
    if not raw:
        return None
    if raw.startswith("{"):
        return credentials.Certificate(json.loads(raw))
    return credentials.Certificate(raw)


def _verify_firebase_token(token: str) -> AuthUser:
    settings = get_settings()
    configured = bool(
        settings.firebase_project_id
        or settings.firebase_service_account_json
        or settings.google_application_credentials
        or settings.firebase_auth_emulator_host
    )
    if not configured:
        # Opt-in only: a bare dev fallback would accept any bearer token.
        if settings.is_dev() and settings.allow_dev_auth:
            uid = hashlib.sha256(token.encode("utf-8")).hexdigest()[:32]
            return AuthUser(uid=f"local:{uid}", is_admin=False, claims={"local": True})
        raise HTTPException(status_code=500, detail="Firebase auth is not configured")

    _export_firebase_emulator_host(settings)

    try:
        import firebase_admin
        from firebase_admin import auth as firebase_auth
        from firebase_admin import credentials
    except Exception as exc:  # pragma: no cover - depends on env
        logger.exception("Firebase Admin SDK import failed")
        raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc

    options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
    with _FIREBASE_INIT_LOCK:
        try:
            try:
                firebase_admin.get_app()
            except ValueError:
                raw = "" if settings.firebase_auth_emulator_host else (
                    settings.firebase_service_account_json or settings.google_application_credentials
                )
                cred = _firebase_credential(raw, credentials) if raw else None
                firebase_admin.initialize_app(cred, options)
        except Exception as exc:
            logger.exception("Firebase Admin SDK initialization failed")
            raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc

    try:
        decoded = firebase_auth.verify_id_token(token, check_revoked=settings.firebase_check_revoked)
    except (
        firebase_auth.InvalidIdTokenError,
        firebase_auth.ExpiredIdTokenError,
        firebase_auth.RevokedIdTokenError,
        firebase_auth.UserDisabledError,
        ValueError,
    ) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase token") from exc
    except Exception as exc:
        logger.exception("Firebase token verification failed")
        raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc

    uid = str(decoded.get("uid") or decoded.get("sub") or "")
    if not uid:
        raise HTTPException(status_code=401, detail="Invalid Firebase token payload")
    if settings.auth_require_verified_email and not bool(decoded.get("email_verified")):
        raise HTTPException(status_code=403, detail="Email verification is required")
    return AuthUser(
        uid=uid,
        email=decoded.get("email"),
        email_verified=bool(decoded.get("email_verified")),
        claims=decoded,
        is_admin=_is_admin_claims(decoded),
    )


def get_current_user(authorization: str | None = Header(default=None)) -> AuthUser:
    settings = get_settings()
    if not settings.auth_required:
        if not settings.is_dev() or not settings.allow_dev_auth:
            raise HTTPException(status_code=500, detail="Anonymous access is disabled")
        return AuthUser(uid="anonymous", is_admin=False, claims={"auth_required": False})

    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(status_code=401, detail="Invalid Authorization header")
    return _verify_firebase_token(parts[1].strip())


def require_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return user
