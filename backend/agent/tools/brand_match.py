"""Conservative near-miss brand detection, used only to *suggest* a correction.

This module never asserts a brand. The entity golden set deliberately expects
abstention on typos (``bpom warda``, ``sunscren azarin``), because guessing a
brand turns an unclear query into a confident wrong product search. Callers use
``fuzzy_brand`` to add a clarification hint ("maksud Anda Wardah?") while the
resolved brand stays empty.

Guard rails: a false suggestion is cheaper than a false match, but it still
needs to be plausible, so we require

* alias length >= 5 (short brands like ``oxy``/``viva`` stay exact-only),
* first character equality,
* length difference <= 2,
* similarity >= 0.88,
* the candidate token is not a stopword, filler, product form or ingredient.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass

from agent.tools.entities import (
    ALIAS_TO_BRAND,
    ALIASES_SORTED,
    FILLER_WORDS,
    GENERIC_PRODUCT_WORDS,
    INGREDIENT_TERMS,
    STOPWORDS,
    _norm,
)

MIN_ALIAS_LEN = 5
MIN_RATIO = 0.88
MAX_LEN_DELTA = 2

_BLOCKED = STOPWORDS | FILLER_WORDS | GENERIC_PRODUCT_WORDS | INGREDIENT_TERMS
_MAX_ALIAS_WORDS = max(len(alias.split()) for alias in ALIASES_SORTED)


@dataclass(frozen=True)
class BrandMatch:
    brand: str
    alias: str
    matched: str
    ratio: float


def _candidate_spans(text: str) -> list[str]:
    tokens = [t for t in _norm(text).split() if t]
    spans: list[str] = []
    for i, tok in enumerate(tokens):
        if tok in _BLOCKED:
            continue
        for width in range(1, _MAX_ALIAS_WORDS + 1):
            span = " ".join(tokens[i : i + width])
            if len(span.replace(" ", "")) >= MIN_ALIAS_LEN:
                spans.append(span)
    return spans


def fuzzy_brand(text: str) -> BrandMatch | None:
    spans = _candidate_spans(text)
    if not spans:
        return None

    aliases = [a for a in ALIASES_SORTED if len(a) >= MIN_ALIAS_LEN and a in ALIAS_TO_BRAND]
    best: BrandMatch | None = None
    for span in spans:
        for alias in aliases:
            if not alias or span[0] != alias[0] or abs(len(span) - len(alias)) > MAX_LEN_DELTA:
                continue
            ratio = difflib.SequenceMatcher(None, span, alias).ratio()
            if ratio < MIN_RATIO:
                continue
            if best is None or ratio > best.ratio:
                best = BrandMatch(
                    brand=ALIAS_TO_BRAND[alias],
                    alias=alias,
                    matched=span,
                    ratio=round(ratio, 4),
                )
    return best
