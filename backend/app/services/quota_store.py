from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from agent.llm.quota import QuotaDecision, QuotaSnapshot

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

PACIFIC_TZ = "America/Los_Angeles"


class PostgresQuotaStore:
    """Postgres-backed equivalent of agent.llm.quota.QuotaStore."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def _tz(self):
        if ZoneInfo is None:  # pragma: no cover
            return timezone.utc
        try:
            return ZoneInfo(PACIFIC_TZ)
        except Exception:  # pragma: no cover
            return timezone.utc

    def _day(self, now_ts: float) -> str:
        dt = datetime.fromtimestamp(now_ts, tz=timezone.utc).astimezone(self._tz())
        return dt.date().isoformat()

    def _seconds_until_pacific_midnight(self, now_ts: float) -> int:
        tz = self._tz()
        now = datetime.fromtimestamp(now_ts, tz=timezone.utc).astimezone(tz)
        tomorrow = now.date() + timedelta(days=1)
        midnight = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=tz)
        return max(int(math.ceil((midnight - now).total_seconds())), 1)

    def snapshot(
        self,
        *,
        now_ts: float | None = None,
        rpm: int = 0,
        tpm: int = 0,
        rpd: int = 0,
        tpd: int = 0,
    ) -> QuotaSnapshot:
        now = time.time() if now_ts is None else now_ts
        day = self._day(now)
        minute_start = now - 60
        with self.engine.connect() as conn:
            minute = conn.execute(
                text(
                    """
                    SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                    FROM llm_calls
                    WHERE ts >= :minute_start AND status IN ('ok', 'error', 'rate_limited')
                    """
                ),
                {"minute_start": minute_start},
            ).mappings().one()
            dayrow = conn.execute(
                text(
                    """
                    SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                    FROM llm_calls
                    WHERE day = :day AND status IN ('ok', 'error', 'rate_limited')
                    """
                ),
                {"day": day},
            ).mappings().one()
        return QuotaSnapshot(
            day=day,
            minute_requests=int(minute["reqs"] or 0),
            minute_tokens=int(minute["toks"] or 0),
            day_requests=int(dayrow["reqs"] or 0),
            day_tokens=int(dayrow["toks"] or 0),
            rpm=rpm,
            tpm=tpm,
            rpd=rpd,
            tpd=tpd,
        )

    def estimate_tokens(self, prompt: str, max_output_tokens: int = 0) -> int:
        prompt_tokens = max(1, math.ceil(len(prompt or "") / 3))
        return prompt_tokens + max(int(max_output_tokens), 0)

    def check(
        self,
        *,
        estimated_tokens: int,
        now_ts: float | None = None,
        rpm: int = 0,
        tpm: int = 0,
        rpd: int = 0,
        tpd: int = 0,
    ) -> QuotaDecision:
        now = time.time() if now_ts is None else now_ts
        snap = self.snapshot(now_ts=now, rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd)
        est = max(int(estimated_tokens), 0)

        if rpd > 0 and snap.day_requests + 1 > rpd:
            return QuotaDecision(False, "rpd_exceeded", self._seconds_until_pacific_midnight(now), snap)
        if tpd > 0 and snap.day_tokens + est > tpd:
            return QuotaDecision(False, "tpd_exceeded", self._seconds_until_pacific_midnight(now), snap)
        if rpm > 0 and snap.minute_requests + 1 > rpm:
            return QuotaDecision(False, "rpm_exceeded", 60, snap)
        if tpm > 0 and snap.minute_tokens + est > tpm:
            return QuotaDecision(False, "tpm_exceeded", 60, snap)
        return QuotaDecision(True, None, None, snap)

    def record(
        self,
        *,
        model: str,
        kind: str,
        status: str,
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int | None = None,
        latency_ms: int | None = None,
        now_ts: float | None = None,
    ) -> None:
        now = time.time() if now_ts is None else now_ts
        total = int(total_tokens) if total_tokens is not None else int(prompt_tokens) + int(output_tokens)
        day = self._day(now)
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO llm_calls(ts, day, model, kind, prompt_tokens, output_tokens, total_tokens, status, latency_ms)
                    VALUES (:ts, :day, :model, :kind, :prompt_tokens, :output_tokens, :total_tokens, :status, :latency_ms)
                    """
                ),
                {
                    "ts": float(now),
                    "day": day,
                    "model": model,
                    "kind": kind,
                    "prompt_tokens": int(prompt_tokens),
                    "output_tokens": int(output_tokens),
                    "total_tokens": int(total),
                    "status": status,
                    "latency_ms": int(latency_ms) if latency_ms is not None else None,
                },
            )
            cutoff = now - 30 * 86400
            conn.execute(text("DELETE FROM llm_calls WHERE ts < :cutoff"), {"cutoff": cutoff})
