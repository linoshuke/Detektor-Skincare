from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
def readyz(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        # Do not expose DSNs/connection errors to unauthenticated callers.
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "db": "error"},
        )
    return {"status": "ready", "db": "ok"}
