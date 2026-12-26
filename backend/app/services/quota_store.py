from __future__ import annotations

import math
import time

from sqlalchemy import text
from sqlalchemy.engine import Engine

from agent.llm.quota import (
    QuotaDecision,
    QuotaSnapshot,
    estimate_prompt_tokens,
    evaluate_quota,
    pacific_day,
)


class PostgresQuotaStore:
    """Postgres-backed equivalent of agent.llm.quota.QuotaStore."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def snapshot(
        self,
        *,
        now_ts: float | None = None,
        rpm: int = 0,
        tpm: int = 0,
        rpd: int = 0,
        tpd: int = 0,
        key_id: str = "",
    ) -> QuotaSnapshot:
        now = time.time() if now_ts is None else now_ts
        day = pacific_day(now)
        minute_start = now - 60
        with self.engine.connect() as conn:
            minute = conn.execute(
                text(
                    """
                    SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                    FROM llm_calls
                    WHERE ts >= :minute_start AND status IN ('ok', 'error', 'rate_limited')
                      AND (:key_id = '' OR key_id = :key_id OR key_id = '')
                    """
                ),
                {"minute_start": minute_start, "key_id": key_id},
            ).mappings().one()
            dayrow = conn.execute(
                text(
                    """
                    SELECT COUNT(*) AS reqs, COALESCE(SUM(total_tokens), 0) AS toks
                    FROM llm_calls
                    WHERE day = :day AND status IN ('ok', 'error', 'rate_limited')
                      AND (:key_id = '' OR key_id = :key_id OR key_id = '')
                    """
                ),
                {"day": day, "key_id": key_id},
            ).mappings().one()
            cooldown = conn.execute(
                text(
                    """
                    SELECT MAX(ts + COALESCE(retry_after_s, 0)) AS until
                    FROM llm_calls
                    WHERE key_id = :key_id AND status IN ('rate_limited', 'unauthorized')
                      AND ts + COALESCE(retry_after_s, 0) > :now
                    """
                ),
                {"key_id": key_id, "now": now},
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
            key_id=key_id,
            cooldown_until=float(cooldown["until"] or 0.0),
        )

    def estimate_tokens(self, prompt: str, max_output_tokens: int = 0) -> int:
        return estimate_prompt_tokens(prompt, max_output_tokens)

    def check(
        self,
        *,
        estimated_tokens: int,
        now_ts: float | None = None,
        rpm: int = 0,
        tpm: int = 0,
        rpd: int = 0,
        tpd: int = 0,
        key_id: str = "",
    ) -> QuotaDecision:
        now = time.time() if now_ts is None else now_ts
        snap = self.snapshot(now_ts=now, rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd, key_id=key_id)
        if snap.cooldown_until > now:
            return QuotaDecision(False, "cooldown", max(int(math.ceil(snap.cooldown_until - now)), 1), snap)
        return evaluate_quota(snap, estimated_tokens=estimated_tokens, now_ts=now, rpm=rpm, tpm=tpm, rpd=rpd, tpd=tpd)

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
        key_id: str = "",
        retry_after_s: int | None = None,
    ) -> None:
        now = time.time() if now_ts is None else now_ts
        total = int(total_tokens) if total_tokens is not None else int(prompt_tokens) + int(output_tokens)
        day = pacific_day(now)
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO llm_calls(ts, day, model, kind, prompt_tokens, output_tokens, total_tokens, status, latency_ms, key_id, retry_after_s)
                    VALUES (:ts, :day, :model, :kind, :prompt_tokens, :output_tokens, :total_tokens, :status, :latency_ms, :key_id, :retry_after_s)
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
                    "key_id": key_id,
                    "retry_after_s": int(retry_after_s) if retry_after_s is not None else None,
                },
            )
            cutoff = now - 30 * 86400
            conn.execute(text("DELETE FROM llm_calls WHERE ts < :cutoff"), {"cutoff": cutoff})
