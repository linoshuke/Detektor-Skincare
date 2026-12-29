from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.auth import AuthUser, get_current_user
from app.config import get_settings
from app.db.session import get_db
from app.services import checks as checks_service
from app.services.inflight import inflight_guard
from app.services.ocr import OcrError, OcrServiceError
from app.services.ocr_storage import get_upload_quota
from app.services.rate_limit import enforce_api_limits, resolve_client_ip

router = APIRouter(prefix="/checks", tags=["checks"])
logger = logging.getLogger(__name__)


class UserDataInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expiry: str | None = Field(default=None, max_length=64)
    pao: str | None = Field(default=None, max_length=64)
    ingredients_text: str | None = Field(default=None, max_length=15_000)


class CheckCreateRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    user_data: UserDataInput | None = None

    @field_validator("query")
    @classmethod
    def _query_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("query must not be blank")
        return value

    @field_validator("user_data")
    @classmethod
    def _user_data_bounded(cls, value: UserDataInput | None) -> UserDataInput | None:
        if value is not None and len(json.dumps(value.model_dump(exclude_none=True), ensure_ascii=False)) > 16_000:
            raise ValueError("user_data is too large")
        return value


class OcrCorrectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brand: str | None = Field(default=None, max_length=128)
    product_name: str | None = Field(default=None, max_length=500)
    ingredients_text: str | None = Field(default=None, max_length=15_000)
    bpom_number: str | None = Field(default=None, max_length=64)
    expiry: str | None = Field(default=None, max_length=64)
    pao_months: int | None = Field(default=None, ge=1, le=36)


class SelectCandidateRequest(BaseModel):
    selected_barcode: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


@router.post("")
def create_check(
    payload: CheckCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    settings = get_settings()
    subject = f"user:{user.uid}" if user.uid else "anon"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        check = checks_service.create_check(
            db, query=payload.query, user_id=user.uid,
            user_data=payload.user_data.model_dump(exclude_none=True) if payload.user_data else None,
        )
        return checks_service.serialize_check(check, include_report=True)


@router.get("")
def list_checks(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    halal_status: Literal[
        "verified", "label_only", "not_found", "unknown", "needs_review", "cert_expired"
    ] | None = Query(default=None),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    checks, has_more = checks_service.list_checks(
        db, user_id=user.uid, limit=limit, offset=offset, halal_status=halal_status
    )
    return {
        "items": [checks_service.serialize_check_summary(check) for check in checks],
        "limit": limit,
        "offset": offset,
        "next_offset": offset + len(checks) if has_more else None,
    }


@router.post("/ocr-scans")
def create_ocr_scan(
    request: Request,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    settings = get_settings()
    subject = f"user:{user.uid}" if user.uid else "anon"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        if image.content_type not in {"image/jpeg", "image/jpg", "image/png", "image/webp"}:
            raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WEBP images are allowed")
        raw = image.file.read(settings.ocr_max_upload_bytes + 1)
        try:
            return checks_service.create_ocr_scan(db, user_id=user.uid, raw=raw)
        except OcrServiceError as exc:
            logger.exception("OCR service failure")
            raise HTTPException(status_code=503, detail="OCR service unavailable") from exc
        except OcrError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/ocr-scans/quota")
def get_ocr_scan_quota(
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    if not user.uid:
        raise HTTPException(status_code=401, detail="Authentication required for image upload")
    enforce_api_limits(db, subject=f"user:{user.uid}", scope="general")
    return get_upload_quota(
        db, user_id=user.uid, limit=get_settings().ocr_upload_daily_limit
    )


@router.patch("/ocr-scans/{scan_id}")
def correct_ocr_scan(
    scan_id: uuid.UUID,
    payload: OcrCorrectionInput,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    return checks_service.correct_ocr_scan(
        db, scan_id=scan_id, user_id=user.uid, corrections=payload.model_dump(exclude_none=True)
    )


@router.post("/ocr-scans/{scan_id}/checks")
def create_check_from_ocr_scan(
    scan_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    settings = get_settings()
    subject = f"user:{user.uid}" if user.uid else "anon"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        check = checks_service.create_check_from_ocr_scan(db, scan_id=scan_id, user_id=user.uid)
        return checks_service.serialize_check(check, include_report=True)


@router.get("/{check_id}")
def get_check(
    check_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    check = checks_service.get_check(db, check_id, user_id=user.uid, is_admin=user.is_admin)
    return checks_service.serialize_check(check, include_report=True)


@router.get("/{check_id}/events")
def get_check_events(
    check_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    subject = f"user:{user.uid}" if user.uid else "anon"
    enforce_api_limits(db, subject=subject, scope="general")
    check = checks_service.get_check(db, check_id, user_id=user.uid, is_admin=user.is_admin)
    events = checks_service.list_events(db, check.id)
    return {"check_id": str(check.id), "items": [checks_service.serialize_event(e) for e in events]}


@router.post("/{check_id}/select-candidate")
def select_candidate(
    check_id: uuid.UUID,
    payload: SelectCandidateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, Any]:
    settings = get_settings()
    subject = f"user:{user.uid}" if user.uid else "anon"
    client_ip = resolve_client_ip(
        request, trusted_proxy_hops=settings.rate_limit_trusted_proxy_hops
    )
    enforce_api_limits(db, subject=subject, scope="run", client_ip=client_ip)
    with inflight_guard(subject, settings.max_inflight_per_user, settings.max_inflight_global):
        check = checks_service.select_candidate(
            db,
            check_id=check_id,
            selected_barcode=payload.selected_barcode,
            user_id=user.uid,
            is_admin=user.is_admin,
        )
        return checks_service.serialize_check(check, include_report=True)
