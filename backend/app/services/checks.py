from __future__ import annotations

import io
import threading
import uuid
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from rich.console import Console
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from agent.conversation import apply_inherited_provenance, product_from_report
from agent.core import SkincareAgent
from agent.narrative import ensure_narrative, narrative_fields
from agent.schemas import AgentReport
from agent.settings import LOGS_DIR, OBF_BASE_URL, USER_AGENT
from agent.tools.halal import HalalClient
from agent.tools.ingredients import IngredientClassifier
from agent.tools.intent import IntentClassifier
from agent.tools.obf import OBFClient
from app.config import get_settings
from app.db.models import ChatSession, Check, CheckEvent, OcrScan
from app.errors import get_request_id, mark_error_logged
from app.services.guest_claims import ensure_guest_active
from app.services.ocr import scan_upload
from app.services.ocr_storage import (
    ensure_upload_allowed,
    get_upload_quota,
    lock_and_check_upload,
    maybe_cleanup_ocr_files,
)
from app.services.runtime_stores import api_runtime_stores

logger = logging.getLogger(__name__)
_STALE_CHECK_ERROR = "Check evaluation timed out"

# Per-process shared services. These are stateless (or thread-safe in
# SkincareAgent's batch path) and expensive to rebuild on every request.
_SHARED_LOCK = threading.Lock()
_SHARED: dict[str, Any] | None = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_query(q: str) -> str:
    return " ".join((q or "").lower().split())


def _report_status(report: AgentReport) -> str:
    hitl = report.hitl
    if hitl and hitl.status == "pending":
        return "pending_hitl"
    if "klarifikasi_diperlukan" in (report.missing_data or []):
        return "needs_clarification"
    return "completed"


def add_event(db: Session, check: Check, event_type: str, payload: dict[str, Any]) -> CheckEvent:
    seq = db.execute(
        update(Check)
        .where(Check.id == check.id)
        .values(event_seq=Check.event_seq + 1)
        .returning(Check.event_seq)
        .execution_options(synchronize_session=False)
    ).scalar_one()
    event = CheckEvent(
        check_id=check.id,
        seq=int(seq),
        event_type=event_type,
        payload=payload,
        created_at=utcnow(),
    )
    db.add(event)
    return event


def _apply_report(check: Check, report: AgentReport) -> None:
    ensure_narrative(report)
    check.report = report.model_dump(mode="json")
    check.verdict = report.verdict
    check.missing_data = list(report.missing_data or [])
    check.hitl = report.hitl.model_dump(mode="json") if report.hitl else None
    check.intents = list(report.intents or [])
    check.entities = dict(report.entities or {})
    check.status = _report_status(report)
    check.completed_at = utcnow() if check.status in {"completed", "needs_clarification"} else None
    check.updated_at = utcnow()


def _shared_services() -> dict[str, Any]:
    """Expensive/stateless services shared across requests.

    OBF/Halal HTTP clients are shared for connection reuse, but OBF/Halal
    wrapper objects are created per request because they keep per-run metadata
    (last_error/last_meta). Classifiers are read-only and expensive to load.
    """
    global _SHARED
    if _SHARED is not None:
        return _SHARED
    with _SHARED_LOCK:
        if _SHARED is None:
            obf = OBFClient(base_url=OBF_BASE_URL, user_agent=USER_AGENT)
            halal = HalalClient()
            _SHARED = {
                # Reuse the underlying httpx clients; wrapper instances stay per-request.
                "obf_http": obf._shared_client,
                "halal_http": halal._shared_client,
                "ingredients": IngredientClassifier(),
                "intent_clf": IntentClassifier(),
            }
            # Prevent wrappers from owning/closing the shared clients on GC paths.
            obf._shared_client = None
            halal._shared_client = None
    return _SHARED


def close_shared_services() -> None:
    global _SHARED
    with _SHARED_LOCK:
        shared, _SHARED = _SHARED, None
    if shared is None:
        return
    for key in ("obf_http", "halal_http"):
        close = getattr(shared.get(key), "close", None)
        if callable(close):
            close()


def _agent() -> SkincareAgent:
    # API mode: no interactive prompts, no local report-file saving.
    shared = _shared_services()
    return SkincareAgent(
        obf=OBFClient(base_url=OBF_BASE_URL, user_agent=USER_AGENT, client=shared["obf_http"]),
        halal=HalalClient(client=shared["halal_http"]),
        ingredients=shared["ingredients"],
        intent_clf=shared["intent_clf"],
        interactive=False,
        # API responses carry the report; keep query text out of stdout/logs.
        console=Console(file=io.StringIO(), force_terminal=False, color_system=None),
        save_reports=False,
        save_dir=LOGS_DIR / "runs",
    )


def _start_check(
    db: Session,
    *,
    query: str,
    user_id: str | None,
    user_data: dict[str, Any] | None,
    scan: OcrScan | None = None,
) -> Check:
    ensure_guest_active(db, user_id)
    check = Check(
        user_id=user_id,
        status="running",
        query=query,
        normalized_query=_normalize_query(query),
        intents=[],
        entities={},
        user_data=dict(user_data or {}),
        missing_data=[],
    )
    db.add(check)
    db.flush()  # assigns check.id
    if scan is not None:
        claimed = db.execute(
            update(OcrScan)
            .where(
                OcrScan.id == scan.id,
                OcrScan.user_id == user_id,
                OcrScan.check_id.is_(None),
            )
            .values(check_id=check.id, updated_at=utcnow())
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="OCR scan already linked to a check")
    add_event(db, check, "check_created", {"query": query, "user_data": dict(user_data or {})})
    db.commit()
    db.refresh(check)
    # End the read transaction before slow external calls; otherwise the
    # connection sits idle-in-transaction for the whole agent run.
    db.rollback()
    return check


def _evaluate_check(
    db: Session,
    check: Check,
    *,
    query: str,
    user_data: dict[str, Any] | None,
) -> Check:
    agent = _agent()
    try:
        with api_runtime_stores(db):
            report = agent.evaluate(query=query, user_data=user_data)
        _apply_report(check, report)
        add_event(
            db,
            check,
            "check_completed",
            {"status": check.status, "overall_risk": (report.verdict or {}).get("overall_risk")},
        )
        db.commit()
        db.refresh(check)
        return check
    except Exception as exc:
        request_id = get_request_id()
        check_id = check.id
        logger.exception(
            "Check evaluation failed request_id=%s check_id=%s",
            request_id,
            check_id,
            extra={"check_id": str(check_id), "request_id": request_id},
        )
        db.rollback()
        check = db.get(Check, check_id)
        if check is not None:
            check.status = "failed"
            check.error = "Check evaluation failed"
            check.updated_at = utcnow()
            add_event(db, check, "check_failed", {"error": check.error})
            db.commit()
            db.refresh(check)
        mark_error_logged(exc)
        raise
    finally:
        agent.close()


def create_check(db: Session, *, query: str, user_id: str | None, user_data: dict[str, Any] | None) -> Check:
    check = _start_check(db, query=query, user_id=user_id, user_data=user_data)
    return _evaluate_check(db, check, query=query, user_data=user_data)


def _get_ocr_scan(db: Session, scan_id: uuid.UUID, user_id: str | None) -> OcrScan:
    scan = db.get(OcrScan, scan_id)
    if scan is None or scan.user_id != user_id:
        raise HTTPException(status_code=404, detail="OCR scan not found")
    return scan


def serialize_ocr_scan(scan: OcrScan) -> dict[str, Any]:
    return {
        "id": str(scan.id),
        "check_id": str(scan.check_id) if scan.check_id else None,
        "media_type": scan.media_type,
        "sha256": scan.sha256,
        "ocr_text": scan.ocr_text,
        "extracted": scan.extracted or {},
        "corrections": scan.corrections or {},
        "image": {
            "width": int(scan.width or 0),
            "height": int(scan.height or 0),
            "original_bytes": int(scan.original_bytes or 0),
            "stored_bytes": int(scan.stored_bytes or 0),
        },
        "created_at": scan.created_at.isoformat() if scan.created_at else None,
        "updated_at": scan.updated_at.isoformat() if scan.updated_at else None,
    }


def create_ocr_scan(db: Session, *, user_id: str | None, raw: bytes) -> dict[str, Any]:
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required for image upload")
    settings = get_settings()
    maybe_cleanup_ocr_files(db)
    ensure_upload_allowed(db, user_id=user_id, limit=settings.ocr_upload_daily_limit)
    db.rollback()  # release read transaction before slow OCR
    result = scan_upload(raw, settings=settings)
    scan = OcrScan(
        id=result["id"], user_id=user_id, storage_path=result["storage_path"], media_type=result["media_type"],
        sha256=result["sha256"], ocr_text=result["ocr_text"], extracted=result["extracted"], corrections={},
        original_bytes=int(result.get("original_bytes") or 0),
        stored_bytes=int(result.get("stored_bytes") or 0),
        width=int(result.get("width") or 0),
        height=int(result.get("height") or 0),
    )
    try:
        ensure_guest_active(db, user_id)
        lock_and_check_upload(db, user_id=user_id, limit=settings.ocr_upload_daily_limit)
        db.add(scan)
        db.commit()
        db.refresh(scan)
    except Exception:
        db.rollback()
        Path(result["storage_path"]).unlink(missing_ok=True)
        raise
    data = serialize_ocr_scan(scan)
    data["quota"] = get_upload_quota(db, user_id=user_id, limit=settings.ocr_upload_daily_limit)
    return data


def correct_ocr_scan(
    db: Session, *, scan_id: uuid.UUID, user_id: str | None, corrections: dict[str, Any]
) -> dict[str, Any]:
    ensure_guest_active(db, user_id)
    scan = _get_ocr_scan(db, scan_id, user_id)
    scan.corrections = {**(scan.corrections or {}), **corrections}
    scan.updated_at = utcnow()
    db.commit()
    db.refresh(scan)
    return serialize_ocr_scan(scan)


def create_check_from_ocr_scan(db: Session, *, scan_id: uuid.UUID, user_id: str | None) -> Check:
    scan = _get_ocr_scan(db, scan_id, user_id)
    if scan.check_id is not None:
        raise HTTPException(status_code=409, detail="OCR scan already linked to a check")
    fields = {**(scan.extracted or {}), **(scan.corrections or {})}
    identity = " ".join(filter(None, [str(fields.get("brand") or "").strip(), str(fields.get("product_name") or "").strip()]))
    bpom_number = str(fields.get("bpom_number") or "").strip()
    query = f"cek halal bpom kandungan expired {identity} {bpom_number}".strip()
    if not identity and not bpom_number:
        query = "cek halal bpom kandungan expired produk skincare dari foto"
    corrected = bool(scan.corrections)
    user_data: dict[str, Any] = {"ocr_scan_id": str(scan.id), "ocr_text": scan.ocr_text}
    if fields.get("ingredients_text"):
        user_data["ingredients_text"] = fields["ingredients_text"]
    if fields.get("expiry"):
        user_data["expiry"] = fields["expiry"]
    if fields.get("pao_months"):
        user_data["pao"] = f"{fields['pao_months']}M"
    check = _start_check(
        db, query=query, user_id=user_id, user_data=user_data, scan=scan
    )
    try:
        check = _evaluate_check(db, check, query=query, user_data=user_data)
    except Exception:
        db.execute(
            update(OcrScan)
            .where(OcrScan.id == scan_id, OcrScan.check_id == check.id)
            .values(check_id=None, updated_at=utcnow())
            .execution_options(synchronize_session=False)
        )
        db.commit()
        raise
    add_event(db, check, "ocr_scan_used", {"ocr_scan_id": str(scan_id), "corrected": corrected})
    db.commit()
    return check


def reap_stale_checks(db: Session, *, now: datetime | None = None) -> int:
    timeout_s = get_settings().check_running_timeout_s
    if timeout_s <= 0:
        return 0
    current = now or utcnow()
    cutoff = current - timedelta(seconds=timeout_s)
    stale = list(
        db.scalars(
            select(Check).where(Check.status == "running", Check.updated_at < cutoff)
        ).all()
    )
    reaped = 0
    for check in stale:
        result = db.execute(
            update(Check)
            .where(
                Check.id == check.id,
                Check.status == "running",
                Check.updated_at < cutoff,
            )
            .values(status="failed", error=_STALE_CHECK_ERROR, updated_at=current)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            continue
        check.status = "failed"
        check.error = _STALE_CHECK_ERROR
        check.updated_at = current
        add_event(
            db,
            check,
            "check_failed",
            {"error": _STALE_CHECK_ERROR, "reason": "stale"},
        )
        if check.session_id is not None:
            db.execute(
                update(ChatSession)
                .where(ChatSession.id == check.session_id)
                .values(updated_at=current)
            )
        reaped += 1
    if reaped:
        db.commit()
    elif stale:
        db.rollback()
    return reaped


def get_check(db: Session, check_id: uuid.UUID, *, user_id: str | None = None, is_admin: bool = False) -> Check:
    check = db.get(Check, check_id)
    if check is None:
        raise HTTPException(status_code=404, detail="Check not found")
    # Legacy imported rows with NULL owner are admin-only, not public.
    # Owned rows (including chat turns) remain private even to admins.
    if check.user_id is None:
        if not is_admin:
            raise HTTPException(status_code=404, detail="Check not found")
    elif check.user_id != user_id:
        raise HTTPException(status_code=404, detail="Check not found")
    return check


def list_checks(
    db: Session,
    *,
    user_id: str | None,
    limit: int,
    offset: int,
    halal_status: str | None = None,
) -> tuple[list[Check], bool]:
    """Return one user's history only; unowned legacy rows are never listed."""
    stmt = select(Check).where(Check.user_id == user_id)
    if halal_status is not None:
        stmt = stmt.where(Check.verdict["halal"].as_string() == halal_status)
    rows = list(
        db.scalars(
            stmt.order_by(Check.created_at.desc(), Check.id.desc())
            .offset(offset)
            .limit(limit + 1)
        ).all()
    )
    return rows[:limit], len(rows) > limit


def list_events(db: Session, check_id: uuid.UUID) -> list[CheckEvent]:
    return list(
        db.scalars(select(CheckEvent).where(CheckEvent.check_id == check_id).order_by(CheckEvent.seq.asc())).all()
    )


def select_candidate(
    db: Session,
    *,
    check_id: uuid.UUID,
    selected_barcode: str,
    user_id: str | None = None,
    is_admin: bool = False,
) -> Check:
    ensure_guest_active(db, user_id)
    check = get_check(db, check_id, user_id=user_id, is_admin=is_admin)
    resumable = {"pending_hitl", "needs_clarification", "completed"}
    if check.status not in resumable:
        raise HTTPException(status_code=409, detail=f"Check status '{check.status}' cannot be resumed")

    hitl = check.hitl or {}
    candidates = hitl.get("candidates") or []
    allowed = {str(c.get("barcode")) for c in candidates if c.get("barcode")}
    if not allowed:
        raise HTTPException(status_code=409, detail="No HITL candidates available for this check")
    if str(selected_barcode) not in allowed:
        raise HTTPException(status_code=400, detail="selected_barcode is not one of the pending candidates")

    # Claim the check atomically so double submits cannot both resume it.
    now = utcnow()
    claimed = db.execute(
        update(Check)
        .where(Check.id == check_id, Check.status.in_(resumable))
        .values(status="running", updated_at=now)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Check status changed; cannot be resumed")
    check.status = "running"
    check.updated_at = now
    add_event(db, check, "candidate_selected", {"selected_barcode": str(selected_barcode)})
    if check.session_id is not None:
        db.execute(update(ChatSession).where(ChatSession.id == check.session_id).values(updated_at=now))
    context_product = None
    context_check_id = check.context_check_id
    if context_check_id is not None:
        source = db.get(Check, context_check_id)
        context_product = product_from_report(source.report) if source else None
    db.commit()
    db.refresh(check)
    # End the read transaction before slow external calls; otherwise the
    # connection sits idle-in-transaction for the whole agent run.
    db.rollback()

    agent = _agent()
    try:
        kwargs: dict[str, Any] = {
            "query": check.query,
            "user_data": check.user_data or {},
            "selected_barcode": str(selected_barcode),
        }
        if context_product is not None:
            kwargs["context_product"] = context_product
            kwargs["context_check_id"] = str(context_check_id) if context_check_id else None
        with api_runtime_stores(db):
            report = agent.evaluate(**kwargs)
        if context_product is not None:
            apply_inherited_provenance(
                report,
                context_check_id=str(context_check_id) if context_check_id else None,
                product=context_product,
            )
        # Mark HITL as selected explicitly (evaluate() re-runs deterministically).
        if report.hitl is None:
            from agent.schemas import HitlEvent
            report.hitl = HitlEvent(status="selected", selected_barcode=str(selected_barcode), selected_by="user")
        else:
            report.hitl.status = "selected"
            report.hitl.selected_barcode = str(selected_barcode)
            report.hitl.selected_by = report.hitl.selected_by or "user"
        _apply_report(check, report)
        add_event(db, check, "check_resumed", {"status": check.status, "selected_barcode": str(selected_barcode)})
        if check.session_id is not None:
            db.execute(
                update(ChatSession).where(ChatSession.id == check.session_id).values(updated_at=utcnow())
            )
        db.commit()
        db.refresh(check)
        return check
    except Exception as exc:
        request_id = get_request_id()
        check_id = check.id
        session_id = check.session_id
        logger.exception(
            "Check resume failed request_id=%s check_id=%s",
            request_id,
            check_id,
            extra={"check_id": str(check_id), "request_id": request_id},
        )
        db.rollback()
        check = db.get(Check, check_id)
        if check is not None:
            check.status = "failed"
            check.error = "Check evaluation failed"
            check.updated_at = utcnow()
            add_event(db, check, "check_failed", {"error": check.error, "during": "select_candidate"})
            if session_id is not None:
                db.execute(
                    update(ChatSession).where(ChatSession.id == session_id).values(updated_at=utcnow())
                )
            db.commit()
            db.refresh(check)
        mark_error_logged(exc)
        raise
    finally:
        agent.close()


def check_source(check: Check) -> str:
    """OCR-origin checks carry a server-injected ocr_scan_id; all others are searched."""
    return "scanned" if (check.user_data or {}).get("ocr_scan_id") else "searched"


def serialize_check(check: Check, *, include_report: bool = True) -> dict[str, Any]:
    reply, follow_ups = narrative_fields(check.report)
    data: dict[str, Any] = {
        "id": str(check.id),
        "user_id": check.user_id,
        "status": check.status,
        "source": check_source(check),
        "query": check.query,
        "intents": check.intents or [],
        "entities": check.entities or {},
        "verdict": check.verdict,
        "missing_data": check.missing_data or [],
        "hitl": check.hitl,
        "error": check.error,
        "reply": reply,
        "follow_ups": follow_ups,
        "created_at": check.created_at.isoformat() if check.created_at else None,
        "updated_at": check.updated_at.isoformat() if check.updated_at else None,
        "completed_at": check.completed_at.isoformat() if check.completed_at else None,
    }
    if include_report:
        data["report"] = check.report
    return data


def serialize_check_summary(check: Check) -> dict[str, Any]:
    reply, _ = narrative_fields(check.report)
    return {
        "id": str(check.id),
        "status": check.status,
        "source": check_source(check),
        "query": check.query,
        "intents": check.intents or [],
        "verdict": check.verdict,
        "missing_data": check.missing_data or [],
        "reply": reply,
        "created_at": check.created_at.isoformat() if check.created_at else None,
        "updated_at": check.updated_at.isoformat() if check.updated_at else None,
        "completed_at": check.completed_at.isoformat() if check.completed_at else None,
    }


def serialize_event(event: CheckEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "check_id": str(event.check_id),
        "seq": event.seq,
        "event_type": event.event_type,
        "payload": event.payload or {},
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
