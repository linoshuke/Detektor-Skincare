from __future__ import annotations

from threading import Lock
from typing import Any, Iterable, Optional

from agent.schemas import Evidence


class EvidenceCollector:
    """Collects evidence records and gives every material claim a stable id."""

    def __init__(self) -> None:
        self._items: list[Evidence] = []
        self._counter = 0
        self._lock = Lock()

    def add(
        self,
        claim: str,
        value: Any = None,
        source: str = "unknown",
        url: Optional[str] = None,
        url_kind: str = "none",
        fetched_at: Optional[str] = None,
        cache_age_s: Optional[int] = None,
        confidence: float = 0.0,
        status: str = "unknown",
        note: Optional[str] = None,
    ) -> Evidence:
        with self._lock:
            self._counter += 1
            ev = Evidence(
                id=f"EV-{self._counter:03d}",
                claim=claim,
                value=value,
                source=source,
                url=url,
                url_kind=url_kind,  # type: ignore[arg-type]
                fetched_at=fetched_at,
                cache_age_s=cache_age_s,
                confidence=confidence,
                status=status,  # type: ignore[arg-type]
                note=note,
            )
            self._items.append(ev)
            return ev

    @property
    def items(self) -> list[Evidence]:
        with self._lock:
            return list(self._items)

    def ids_for(self, *claims: str) -> list[str]:
        wanted = set(claims)
        with self._lock:
            return [e.id for e in self._items if e.claim in wanted]

    def first(self, claim: str) -> Evidence | None:
        with self._lock:
            return next((e for e in self._items if e.claim == claim), None)

    def extend(self, evidence: Iterable[Evidence]) -> None:
        for ev in evidence:
            with self._lock:
                if not ev.id:
                    self._counter += 1
                    ev = ev.model_copy(update={"id": f"EV-{self._counter:03d}"})
                self._items.append(ev)
