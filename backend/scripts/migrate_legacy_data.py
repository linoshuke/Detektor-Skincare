from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.cache import hash_cache_key
from app.config import get_settings
from app.db.models import Check, CheckEvent, ExternalCache
from app.db.session import get_engine


def _parse_dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    v = value.strip()
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _guess_status(report: dict[str, Any]) -> str:
    hitl = report.get("hitl") or {}
    hitl_status = hitl.get("status")
    if hitl_status == "pending":
        return "pending_hitl"
    missing = report.get("missing_data") or []
    if any(m == "klarifikasi_diperlukan" for m in missing):
        return "needs_clarification"
    if report.get("verdict"):
        return "completed"
    return "completed"


def _normalize_query(q: str) -> str:
    return " ".join((q or "").lower().split())


def import_runs(engine, runs_dir: Path, owner_uid: str | None, dry_run: bool) -> dict[str, int]:
    """Import legacy run JSON via the ORM so id/JSON types stay portable."""
    stats = {"scanned": 0, "inserted": 0, "skipped": 0}
    files = sorted(runs_dir.glob("*.json")) if runs_dir.exists() else []

    with Session(engine) as session:
        # Legacy import is one-shot/offline; a Python-side dedup set avoids
        # dialect-specific JSON operators and makes --dry-run accurate too.
        existing = {
            (data or {}).get("legacy_key")
            for data in session.scalars(select(Check.user_data))
        }
        for path in files:
            stats["scanned"] += 1
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                stats["skipped"] += 1
                continue
            if not isinstance(report, dict):
                stats["skipped"] += 1
                continue

            created_at = _parse_dt(report.get("created_at")) or datetime.fromtimestamp(
                path.stat().st_mtime, tz=timezone.utc
            )
            query = str(report.get("query") or "")
            key = f"legacy_run:{path.name}"
            if key in existing:
                stats["skipped"] += 1
                continue
            if dry_run:
                stats["inserted"] += 1
                existing.add(key)
                continue

            check = Check(
                id=uuid.uuid4(),
                user_id=owner_uid,
                status=_guess_status(report),
                event_seq=1,
                query=query,
                normalized_query=_normalize_query(query),
                intents=report.get("intents") or [],
                entities=report.get("entities") or {},
                user_data={"legacy_key": key, "legacy_path": path.as_posix()},
                report=report,
                verdict=report.get("verdict"),
                missing_data=report.get("missing_data") or [],
                hitl=report.get("hitl"),
                error=None,
                created_at=created_at,
                updated_at=created_at,
                completed_at=created_at,
            )
            session.add(check)
            session.flush()
            session.add(
                CheckEvent(
                    check_id=check.id,
                    seq=1,
                    event_type="legacy_imported",
                    payload={"source": "legacy_run_json", "path": path.as_posix()},
                    created_at=created_at,
                )
            )
            existing.add(key)
            stats["inserted"] += 1
        if not dry_run:
            session.commit()
    return stats


def import_http_cache(engine, sqlite_path: Path, dry_run: bool) -> dict[str, int]:
    stats = {"scanned": 0, "inserted": 0, "skipped": 0}
    if not sqlite_path.exists():
        return stats
    con = sqlite3.connect(sqlite_path)
    try:
        rows = con.execute("SELECT key, ts, value FROM cache").fetchall()
    finally:
        con.close()

    with Session(engine) as session:
        existing = set(session.scalars(select(ExternalCache.key)).all())
        for raw_key, ts, value in rows:
            stats["scanned"] += 1
            try:
                parsed = json.loads(value)
            except Exception:
                stats["skipped"] += 1
                continue
            key = hash_cache_key(raw_key)
            if key in existing:
                stats["skipped"] += 1
                continue
            if not dry_run:
                session.add(ExternalCache(key=key, ts=float(ts), value=parsed))
            existing.add(key)
            stats["inserted"] += 1
        if not dry_run:
            session.commit()
    return stats


def import_llm_usage(engine, sqlite_path: Path, dry_run: bool) -> dict[str, int]:
    stats = {"scanned": 0, "inserted": 0, "skipped": 0}
    if not sqlite_path.exists():
        return stats
    con = sqlite3.connect(sqlite_path)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT ts, day, model, kind, prompt_tokens, output_tokens, total_tokens, status, latency_ms FROM llm_calls"
        ).fetchall()
    finally:
        con.close()

    if dry_run:
        stats["scanned"] = len(rows)
        stats["inserted"] = len(rows)
        return stats

    with engine.begin() as conn:
        for row in rows:
            stats["scanned"] += 1
            exists = conn.execute(
                text(
                    """
                    SELECT 1 FROM llm_calls
                    WHERE ts = :ts AND model = :model AND kind = :kind AND status = :status AND total_tokens = :total_tokens
                    LIMIT 1
                    """
                ),
                {
                    "ts": float(row["ts"]),
                    "model": row["model"],
                    "kind": row["kind"],
                    "status": row["status"],
                    "total_tokens": int(row["total_tokens"]),
                },
            ).fetchone()
            if exists:
                stats["skipped"] += 1
                continue
            conn.execute(
                text(
                    """
                    INSERT INTO llm_calls (ts, day, model, kind, prompt_tokens, output_tokens, total_tokens, status, latency_ms)
                    VALUES (:ts, :day, :model, :kind, :prompt_tokens, :output_tokens, :total_tokens, :status, :latency_ms)
                    """
                ),
                {
                    "ts": float(row["ts"]),
                    "day": row["day"],
                    "model": row["model"],
                    "kind": row["kind"],
                    "prompt_tokens": int(row["prompt_tokens"]),
                    "output_tokens": int(row["output_tokens"]),
                    "total_tokens": int(row["total_tokens"]),
                    "status": row["status"],
                    "latency_ms": row["latency_ms"],
                },
            )
            stats["inserted"] += 1
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Import legacy JSON logs and SQLite caches into Postgres")
    parser.add_argument("--database-url", default=None, help="Override DATABASE_URL")
    parser.add_argument("--runs-dir", default=None, help="Path to logs/runs")
    parser.add_argument("--cache-db", default=None, help="Path to legacy http_cache.db")
    parser.add_argument("--llm-db", default=None, help="Path to legacy llm_usage.db")
    parser.add_argument("--owner-uid", default=os.getenv("LEGACY_OWNER_UID"), help="Firebase UID to own imported runs")
    parser.add_argument(
        "--allow-unowned",
        action="store_true",
        help="Import legacy runs with user_id NULL (admin-only in the API)",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    runs_dir = Path(args.runs_dir) if args.runs_dir else (settings.logs_dir / "runs")
    cache_db = Path(args.cache_db) if args.cache_db else settings.cache_db_path
    llm_db = Path(args.llm_db) if args.llm_db else settings.llm_usage_db_path

    if (
        not args.dry_run
        and runs_dir.exists()
        and any(runs_dir.glob("*.json"))
        and not args.owner_uid
        and not args.allow_unowned
    ):
        parser.error("--owner-uid is required to import runs (or pass --allow-unowned for admin-only rows)")

    engine = get_engine(args.database_url or settings.database_url)

    result = {
        "dry_run": args.dry_run,
        "runs_dir": str(runs_dir),
        "cache_db": str(cache_db),
        "llm_db": str(llm_db),
        "owner_uid": args.owner_uid,
        "runs": import_runs(engine, runs_dir, args.owner_uid, args.dry_run),
        "http_cache": import_http_cache(engine, cache_db, args.dry_run),
        "llm_calls": import_llm_usage(engine, llm_db, args.dry_run),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
