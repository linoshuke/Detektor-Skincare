from __future__ import annotations

import asyncio
import logging

from app.db.session import db_active_recently, get_sessionmaker
from app.services.checks import reap_stale_checks

logger = logging.getLogger(__name__)


def reap_once() -> int:
    with get_sessionmaker()() as db:
        return reap_stale_checks(db)


async def run_check_reaper(interval_s: float) -> None:
    while True:
        await asyncio.sleep(interval_s)
        if not db_active_recently():
            continue
        try:
            await asyncio.to_thread(reap_once)
        except Exception:
            logger.warning("Stale check reaper failed", exc_info=True)
