from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import get_db
from app.services.guest_claims import is_guest_claimed

logger = logging.getLogger(__name__)

AuthProvider = Literal["firebase", "guest", "dev", "open"]


@dataclass
class AuthUser:
    uid: str
    email: str | None = None
    email_verified: bool = False
    claims: dict[str, Any] | None = None
    is_admin: bool = False
    provider: AuthProvider = "firebase"

    @property
    def is_guest(self) -> bool:
        return self.provider in {"guest", "dev", "open"}


_FIREBASE_INIT_LOCK = threading.Lock()
_FIREBASE_SDK: tuple[Any, Any, Any] | None = None
_FIREBASE_APP_KEY: tuple[str, str, str] | None = None


def _reset_firebase_state_for_tests() -> None:
    """Clear the cached Admin SDK/app so tests can patch SDK entry points."""
    global _FIREBASE_SDK, _FIREBASE_APP_KEY
    with _FIREBASE_INIT_LOCK:
        _FIREBASE_SDK = None
        _FIREBASE_APP_KEY = None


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


def _firebase_sdk():
    global _FIREBASE_SDK
    if _FIREBASE_SDK is None:
        try:
            import firebase_admin
            from firebase_admin import auth as firebase_auth
            from firebase_admin import credentials
        except Exception as exc:  # pragma: no cover - depends on env
            logger.exception("Firebase Admin SDK import failed")
            raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc
        _FIREBASE_SDK = (firebase_admin, firebase_auth, credentials)
    return _FIREBASE_SDK


def _firebase_config_key(settings) -> tuple[str, str, str]:
    host = settings.firebase_auth_emulator_host.strip() if settings.firebase_auth_emulator_host else ""
    raw = settings.firebase_service_account_json or settings.google_application_credentials
    credential = ""
    if raw and raw.strip():
        raw = raw.strip()
        credential = (
            "json:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()
            if raw.startswith("{")
            else "file:" + str(Path(raw).resolve())
        )
    return (settings.firebase_project_id or "", host if settings.is_dev() else "", credential)


def _ensure_firebase_app(settings):
    """Import and initialize the Admin SDK once per process/configuration."""
    global _FIREBASE_APP_KEY
    firebase_admin, firebase_auth, credentials = _firebase_sdk()
    _export_firebase_emulator_host(settings)
    key = _firebase_config_key(settings)
    if _FIREBASE_APP_KEY == key:
        return firebase_admin, firebase_auth, credentials

    with _FIREBASE_INIT_LOCK:
        if _FIREBASE_APP_KEY != key:
            try:
                try:
                    firebase_admin.get_app()
                except ValueError:
                    raw = "" if settings.firebase_auth_emulator_host else (
                        settings.firebase_service_account_json or settings.google_application_credentials
                    )
                    cred = _firebase_credential(raw, credentials) if raw else None
                    options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
                    firebase_admin.initialize_app(cred, options)
                _FIREBASE_APP_KEY = key
            except Exception as exc:
                _FIREBASE_APP_KEY = None
                logger.exception("Firebase Admin SDK initialization failed")
                raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc
    return firebase_admin, firebase_auth, credentials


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
            return AuthUser(
                uid=f"local:{uid}", is_admin=False, claims={"local": True}, provider="dev"
            )
        logger.error("Firebase auth is not configured")
        raise HTTPException(status_code=500, detail="Internal server error")

    _, firebase_auth, _ = _ensure_firebase_app(settings)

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
    firebase_claims = decoded.get("firebase")
    sign_in_provider = (
        firebase_claims.get("sign_in_provider")
        if isinstance(firebase_claims, dict)
        else None
    )
    is_anonymous = sign_in_provider == "anonymous"
    if settings.auth_require_verified_email and not is_anonymous and not bool(decoded.get("email_verified")):
        raise HTTPException(status_code=403, detail="Email verification is required")
    return AuthUser(
        uid=uid,
        email=decoded.get("email"),
        email_verified=bool(decoded.get("email_verified")),
        claims=decoded,
        is_admin=False if is_anonymous else _is_admin_claims(decoded),
        provider="guest" if is_anonymous else "firebase",
    )


def delete_firebase_user(uid: str) -> bool:
    """Delete an anonymous Firebase account after its data was claimed.

    Returns True when the user is gone (including already-deleted); False on
    transient/permission errors, which are logged without breaking the claim.
    """
    settings = get_settings()
    _, firebase_auth, _ = _ensure_firebase_app(settings)
    try:
        firebase_auth.delete_user(uid)
    except firebase_auth.UserNotFoundError:
        return True
    except Exception:
        logger.warning("Failed to delete anonymous Firebase user %s", uid, exc_info=True)
        return False
    return True


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session | None = Depends(get_db),
) -> AuthUser:
    settings = get_settings()
    if not settings.auth_required:
        if not settings.is_dev() or not settings.allow_dev_auth:
            logger.error("Anonymous access is disabled outside development")
            raise HTTPException(status_code=500, detail="Internal server error")
        return AuthUser(
            uid="anonymous", is_admin=False, claims={"auth_required": False}, provider="open"
        )

    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(status_code=401, detail="Invalid Authorization header")
    user = _verify_firebase_token(parts[1].strip())
    if user.provider == "guest" and isinstance(db, Session) and is_guest_claimed(db, user.uid):
        raise HTTPException(status_code=401, detail="Guest session has already been claimed")
    return user


def require_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return user
