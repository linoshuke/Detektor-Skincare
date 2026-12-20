"""Set or remove Firebase admin claim for one user.

Requires FIREBASE_PROJECT_ID plus Application Default Credentials, a service-account
JSON, or Firebase Auth Emulator configuration in backend/.env.
"""

from __future__ import annotations

import argparse

import firebase_admin
from firebase_admin import auth, credentials

from app.auth import _export_firebase_emulator_host, _firebase_credential
from app.config import get_settings


def _initialize() -> None:
    settings = get_settings()
    _export_firebase_emulator_host(settings)
    try:
        firebase_admin.get_app()
        return
    except ValueError:
        pass
    if not settings.firebase_project_id:
        raise RuntimeError("FIREBASE_PROJECT_ID is required")
    if settings.firebase_auth_emulator_host:
        firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})
        return
    raw = settings.firebase_service_account_json or settings.google_application_credentials
    if raw:
        cred = _firebase_credential(raw, credentials)
        firebase_admin.initialize_app(cred, {"projectId": settings.firebase_project_id})
        return
    firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})


def main() -> None:
    parser = argparse.ArgumentParser(description="Set Firebase custom admin claim")
    parser.add_argument("--uid", required=True, help="Firebase Authentication user UID")
    parser.add_argument("--admin", choices=("true", "false"), default="true")
    args = parser.parse_args()

    _initialize()
    auth.set_custom_user_claims(args.uid, {"admin": args.admin == "true"})
    print(f"admin={args.admin} set for uid={args.uid}")
    print("User must sign out/in or force-refresh their ID token before claim changes apply.")


if __name__ == "__main__":
    main()
