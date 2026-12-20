from __future__ import annotations

import re
from datetime import datetime, timezone

from agent.schemas import ExpiryResult


DATE_PATTERNS = [
    (re.compile(r"\b(20\d{2})[-/.](0?[1-9]|1[0-2])[-/.](0?[1-9]|[12]\d|3[01])\b"), "%Y-%m-%d"),
    (re.compile(r"\b(0?[1-9]|[12]\d|3[01])[-/.](0?[1-9]|1[0-2])[-/.](20\d{2})\b"), "%d-%m-%Y"),
    (re.compile(r"\b(0?[1-9]|1[0-2])[-/.](20\d{2})\b"), "%m-%Y"),
    (re.compile(r"\b(20\d{2})[-/.](0?[1-9]|1[0-2])\b"), "%Y-%m"),
]


def parse_date(text: str) -> datetime | None:
    text = text.strip()
    for rx, fmt in DATE_PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        s = m.group(0).replace("/", "-").replace(".", "-")
        # normalize
        try:
            if fmt == "%Y-%m-%d":
                return datetime.strptime(s, "%Y-%m-%d")
            if fmt == "%d-%m-%Y":
                return datetime.strptime(s, "%d-%m-%Y")
            if fmt == "%m-%Y":
                parts = s.split("-")
                return datetime(int(parts[1]), int(parts[0]), 1)
            if fmt == "%Y-%m":
                parts = s.split("-")
                return datetime(int(parts[0]), int(parts[1]), 1)
        except ValueError:
            continue
    # Handle formats like 11/2028
    m = re.search(r"\b(\d{1,2})/(\d{4})\b", text)
    if m:
        mo, yr = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12:
            return datetime(yr, mo, 1)
    return None


def is_expired(expiration_date: str | None, now: datetime | None = None) -> bool | None:
    if not expiration_date:
        return None
    dt = parse_date(expiration_date)
    if not dt:
        return None
    now = now or datetime.now(timezone.utc)
    if len(expiration_date.strip()) <= 7:
        return (dt.year, dt.month) < (now.year, now.month)
    return dt.date() < now.date()


def check_expiry(expiration_date: str | None, period_after_opening: str | None = None, now: datetime | None = None) -> ExpiryResult:
    now = now or datetime.now(timezone.utc)
    if not expiration_date:
        return ExpiryResult(
            status="unknown",
            period_after_opening=period_after_opening,
            note="Tanggal expired tidak ditemukan di data produk. Cek kemasan fisik (EXP/PAO).",
        )
    expired = is_expired(expiration_date, now)
    if expired is None:
        return ExpiryResult(status="needs_review", expiration_date=expiration_date, period_after_opening=period_after_opening, note="Format tanggal expired tidak dikenali; perlu cek manual.")
    status = "expired" if expired else "ok"
    note = "Produk terindikasi sudah lewat tanggal expired." if expired else "Tanggal expired masih berlaku (berdasarkan data yang tersedia)."
    if period_after_opening:
        note += f" Perhatikan juga PAO: {period_after_opening}."
    return ExpiryResult(status=status, expiration_date=expiration_date, period_after_opening=period_after_opening, note=note)
