from __future__ import annotations

import math
import sqlite3
import time
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

PACIFIC_TZ = "America/Los_Angeles"
_DEFAULT_USAGE_DB = Path("data/cache/llm_usage.db")

_QUOTA_STORE: ContextVar[Any | None] = ContextVar("skincare_quota_store", default=None)


def _pacific_tz():
    if ZoneInfo is None:  # pragma: no cover - depends on env
        return timezone.utc
    try:
        return ZoneInfo(PACIFIC_TZ)
    except Exception:  # pragma: no cover - missing tzdata
        return timezone.utc


def pacific_day(now_ts: float) -> str:
    dt = datetime.fromtimestamp(now_ts, tz=timezone.utc).astimezone(_pacific_tz())
    return dt.date().isoformat()


def seconds_until_pacific_midnight(now_ts: float) -> int:
    tz = _pacific_tz()
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc).astimezone(tz)
    tomorrow = now.date() + timedelta(days=1)
    midnight = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=tz)
    return max(int(math.ceil((midnight - now).total_seconds())), 1)


def estimate_prompt_tokens(prompt: str, max_output_tokens: int = 0) -> int:
    prompt_tokens = max(1, math.ceil(len(prompt or "") / 3))
    return prompt_tokens + max(int(max_output_tokens), 0)


def evaluate_quota(
    snapshot: QuotaSnapshot,
    *,
    estimated_tokens: int,
    now_ts: float,
    rpm: int = 0,
    tpm: int = 0,
    rpd: int = 0,
    tpd: int = 0,
) -> QuotaDecision:
    est = max(int(estimated_tokens), 0)
    if rpd > 0 and snapshot.day_requests + 1 > rpd:
        return QuotaDecision(False, "rpd_exceeded", seconds_until_pacific_midnight(now_ts), snapshot)
    if tpd > 0 and snapshot.day_tokens + est > tpd:
        return QuotaDecision(False, "tpd_exceeded", seconds_until_pacific_midnight(now_ts), snapshot)
    if rpm > 0 and snapshot.minute_requests + 1 > rpm:
        return QuotaDecision(False, "rpm_exceeded", 60, snapshot)
    if tpm > 0 and snapshot.minute_tokens + est > tpm:
        return QuotaDecision(False, "tpm_exceeded", 60, snapshot)
    return QuotaDecision(True, None, None, snapshot)


def configure_quota_store(store: Any | None):
    return _QUOTA_STORE.set(store)


def reset_quota_store(token) -> None:
    _QUOTA_STORE.reset(token)


def get_quota_store() -> Any | None:
    return _QUOTA_STORE.get()


class QuotaExceeded(RuntimeError):
    def __init__(self, reason: str, retry_after_s: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.retry_after_s = retry_after_s


@dataclass(frozen=True)
class QuotaSnapshot:
    day: str
    minute_requests: int
    minute_tokens: int
    day_requests: int
    day_tokens: int
    rpm: int
    tpm: int
    rpd: int
    tpd: int

    @property
    def remaining_requests_today(self) -> int | None:
        if self.rpd <= 0:
            return None
        return max(self.rpd - self.day_requests, 0)

    @property
    def remaining_tokens_today(self) -> int | None:
        if self.tpd <= 0:
            return None
        return max(self.tpd - self.day_tokens, 0)

    def as_dict(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "minute_requests": self.minute_requests,
            "minute_tokens": self.minute_tokens,
            "day_requests": self.day_requests,
            "day_tokens": self.day_tokens,
            "rpm": self.rpm,
            "tpm": self.tpm,
            "rpd": self.rpd,
            "tpd": self.tpd,
            "remaining_requests_today": self.remaining_requests_today,
            "remaining_tokens_today": self.remaining_tokens_today,
        }


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    reason: str | None
    retry_after_s: int | None
    snapshot: QuotaSnapshot


class QuotaStore:
    def __init__(self, db_path: str | Path = _DEFAULT_USAGE_DB):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    day TEXT NOT NULL,
                    model TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    latency_ms INTEGER
                )
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_llm_calls_ts ON llm_calls(ts)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_llm_calls_day ON llm_calls(day)")
            con.commit()
        finally:
            con.close()

    def snapshot(self, *, now_ts: float | None = None, rpm: int = 0, tpm: int = 0, rpd: int = 0, tpd: int = 0) -> QuotaSnapshot:
        now = time.time() if now_ts is None else now_ts
        day = pacific_day(now)
        minute_start = now - 60
        con = self._connect()
        try:
            minute = con.execute(
                """
                SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                FROM llm_calls
                WHERE ts >= ? AND status IN ('ok', 'error', 'rate_limited')
                """,
                (minute_start,),
            ).fetchone()
            dayrow = con.execute(
                """
                SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                FROM llm_calls
                WHERE day = ? AND status IN ('ok', 'error', 'rate_limited')
                """,
                (day,),
            ).fetchone()
        finally:
            con.close()
        return QuotaSnapshot(
            day=day,
            minute_requests=int(minute["reqs"] or 0),
            minute_tokens=int(minute["toks"] or 0),
            day_requests=int(dayrow["reqs"] or 0),
            day_tokens=int(dayrow["toks"] or 0),
            rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd,
        )

    def estimate_tokens(self, prompt: str, max_output_tokens: int = 0) -> int:
        return estimate_prompt_tokens(prompt, max_output_tokens)

    def check(self, *, estimated_tokens: int, now_ts: float | None = None, rpm: int = 0, tpm: int = 0, rpd: int = 0, tpd: int = 0) -> QuotaDecision:
        now = time.time() if now_ts is None else now_ts
        snap = self.snapshot(now_ts=now, rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd)
        return evaluate_quota(snap, estimated_tokens=estimated_tokens, now_ts=now, rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd)

    def record(self, *, model: str, kind: str, status: str, prompt_tokens: int = 0, output_tokens: int = 0, total_tokens: int | None = None, latency_ms: int | None = None, now_ts: float | None = None) -> None:
        now = time.time() if now_ts is None else now_ts
        total = int(total_tokens) if total_tokens is not None else int(prompt_tokens) + int(output_tokens)
        day = pacific_day(now)
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO llm_calls(ts, day, model, kind, prompt_tokens, output_tokens, total_tokens, status, latency_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (float(now), day, model, kind, int(prompt_tokens), int(output_tokens), int(total), status, int(latency_ms) if latency_ms is not None else None),
            )
            cutoff = now - 30 * 86400
            con.execute("DELETE FROM llm_calls WHERE ts < ?", (cutoff,))
            con.commit()
        finally:
            con.close()


class QuotaStoreRouter:
    """Delegates to a configured context store (API/DB) or local SQLite store (CLI/tests)."""

    def __init__(self, db_path: str | Path = _DEFAULT_USAGE_DB):
        self.db_path = Path(db_path)
        self._local: QuotaStore | None = None

    def _store(self):
        store = _QUOTA_STORE.get()
        if store is not None:
            return store
        if self._local is None:
            self._local = QuotaStore(self.db_path)
        return self._local

    def snapshot(self, *args, **kwargs):
        return self._store().snapshot(*args, **kwargs)

    def estimate_tokens(self, *args, **kwargs):
        return self._store().estimate_tokens(*args, **kwargs)

    def check(self, *args, **kwargs):
        return self._store().check(*args, **kwargs)

    def record(self, *args, **kwargs):
        return self._store().record(*args, **kwargs)
