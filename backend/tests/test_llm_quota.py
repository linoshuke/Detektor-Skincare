from __future__ import annotations

from datetime import datetime, timezone

from agent.llm.quota import QuotaStore


def test_quota_allows_and_records(tmp_path):
    db = tmp_path / "usage.db"
    store = QuotaStore(db)
    now = 1_700_000_000.0
    decision = store.check(estimated_tokens=100, now_ts=now, rpm=10, tpm=1000, rpd=100, tpd=10000)
    assert decision.allowed is True
    store.record(model="gemini-3.5-flash-lite", kind="ping", status="ok", prompt_tokens=10, output_tokens=2, total_tokens=12, now_ts=now)
    snap = store.snapshot(now_ts=now, rpm=10, tpm=1000, rpd=100, tpd=10000)
    assert snap.minute_requests == 1
    assert snap.day_requests == 1
    assert snap.day_tokens == 12


def test_quota_blocks_rpm(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    now = 1_700_000_000.0
    store.record(model="m", kind="generate", status="ok", total_tokens=10, now_ts=now)
    store.record(model="m", kind="generate", status="ok", total_tokens=10, now_ts=now + 1)
    decision = store.check(estimated_tokens=5, now_ts=now + 2, rpm=2, tpm=1000, rpd=100, tpd=10000)
    assert decision.allowed is False
    assert decision.reason == "rpm_exceeded"
    assert decision.retry_after_s == 60


def test_quota_blocks_daily_and_reports_pacific_reset(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    # 2024-01-01 07:30:00 UTC is 2023-12-31 23:30:00 Pacific (still same Pacific day)
    now = datetime(2024, 1, 1, 7, 30, tzinfo=timezone.utc).timestamp()
    store.record(model="m", kind="generate", status="ok", total_tokens=10, now_ts=now)
    decision = store.check(estimated_tokens=1, now_ts=now + 10, rpm=10, tpm=1000, rpd=1, tpd=10000)
    assert decision.allowed is False
    assert decision.reason == "rpd_exceeded"
    # about 30 minutes until Pacific midnight
    assert 1700 < (decision.retry_after_s or 0) < 1900
    snap = decision.snapshot
    assert snap.day == "2023-12-31"


def test_quota_blocks_tpd(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    now = 1_700_000_000.0
    store.record(model="m", kind="generate", status="ok", total_tokens=900, now_ts=now)
    decision = store.check(estimated_tokens=200, now_ts=now + 1, rpm=10, tpm=10000, rpd=100, tpd=1000)
    assert decision.allowed is False
    assert decision.reason == "tpd_exceeded"


def test_quota_window_rolls_off(tmp_path):
    store = QuotaStore(tmp_path / "usage.db")
    now = 1_700_000_000.0
    store.record(model="m", kind="generate", status="ok", total_tokens=10, now_ts=now - 61)
    decision = store.check(estimated_tokens=1, now_ts=now, rpm=1, tpm=1000, rpd=100, tpd=10000)
    assert decision.allowed is True
