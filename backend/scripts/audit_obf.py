"""Audit the cached Open Beauty Facts responses for field completeness.

This is an honesty artifact, not a completeness fix. The cache is a
convenience sample of development queries, so the numbers describe what the
agent actually saw, not the whole OBF database.

Run: python scripts/audit_obf.py
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache/http_cache.db"
OUT = ROOT / "eval/reports/obf_audit.json"

# Fields the agent depends on. `url` is not requested by the current search
# fields but is included when present in older cache entries.
FIELDS = [
    "product_name",
    "brands",
    "ingredients_text",
    "expiration_date",
    "labels_tags",
    "categories_tags",
    "url",
]

PLACEHOLDER_RE = re.compile(r"^(rh|nr|no|batch|lot)[\s.:-]*\d*$", re.I)


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict)):
        return len(value) == 0
    return False


def _ingredient_quality(text: str | None) -> str:
    text = (text or "").strip()
    if not text:
        return "missing"
    if PLACEHOLDER_RE.match(text):
        return "placeholder"
    if len(text) < 20:
        return "too_short"
    if "," not in text and ";" not in text:
        return "no_separator"
    return "usable"


def _load_rows(con: sqlite3.Connection) -> list[tuple[str, dict]]:
    rows: list[tuple[str, dict]] = []
    for key, value in con.execute("select key, value from cache"):
        if "/cgi/search.pl" not in key:
            continue
        try:
            payload = json.loads(value)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        rows.append((key, payload))
    return rows


def main() -> None:
    if not CACHE.exists():
        raise SystemExit(f"cache not found: {CACHE}")

    con = sqlite3.connect(CACHE)
    try:
        rows = _load_rows(con)
    finally:
        con.close()

    queries: list[dict] = []
    products: dict[str, dict] = {}
    duplicate_codes: Counter[str] = Counter()

    for key, payload in rows:
        params: dict = {}
        try:
            params = json.loads(key.split("|", 1)[1])
        except (IndexError, ValueError):
            pass
        query = params.get("search_terms")
        found = payload.get("products") or []
        usable = [
            p
            for p in found
            if isinstance(p, dict) and not _is_blank(p.get("product_name") or p.get("code"))
        ]
        queries.append(
            {
                "query": query,
                "returned": len(found),
                "usable": len(usable),
                "zero_result": len(found) == 0,
            }
        )
        for p in found:
            if not isinstance(p, dict):
                continue
            code = str(p.get("code") or "").strip()
            ident = code or f"name:{str(p.get('product_name') or '').strip().lower()}"
            if not ident or ident == "name:":
                continue
            duplicate_codes[ident] += 1
            products.setdefault(ident, p)

    n_products = len(products)
    n_queries = len(queries)
    field_missing: dict[str, int] = {field: 0 for field in FIELDS}
    field_placeholder: dict[str, int] = {field: 0 for field in FIELDS}
    ing_quality: Counter[str] = Counter()
    halal_tagged = 0
    labels_any = 0

    for p in products.values():
        for field in FIELDS:
            value = p.get(field)
            if _is_blank(value):
                field_missing[field] += 1
            elif isinstance(value, str) and PLACEHOLDER_RE.match(value.strip()):
                field_placeholder[field] += 1
        ing_quality[_ingredient_quality(p.get("ingredients_text"))] += 1
        labels = p.get("labels_tags") or []
        if isinstance(labels, str):
            labels = [labels]
        if labels:
            labels_any += 1
            if any("halal" in str(tag).lower() for tag in labels):
                halal_tagged += 1

    def rate(n: int, d: int) -> float:
        return round(n / d, 3) if d else 0.0

    usable_ingredients = ing_quality["usable"]
    report = {
        "source": "data/cache/http_cache.db",
        "n_cached_queries": n_queries,
        "n_unique_products": n_products,
        "n_duplicate_records": sum(c - 1 for c in duplicate_codes.values() if c > 1),
        "zero_result_queries": sum(1 for q in queries if q["zero_result"]),
        "zero_result_rate": rate(sum(1 for q in queries if q["zero_result"]), n_queries),
        "field_missing": field_missing,
        "field_missing_rate": {k: rate(v, n_products) for k, v in field_missing.items()},
        "field_placeholder": field_placeholder,
        "ingredient_quality": dict(ing_quality),
        "ingredient_usable_rate": rate(usable_ingredients, n_products),
        "labels_present": labels_any,
        "labels_halal_tagged": halal_tagged,
        "queries": queries,
        "products": [
            {
                "code": str(p.get("code") or ""),
                "name": p.get("product_name"),
                "brand": p.get("brands"),
                "ingredient_quality": _ingredient_quality(p.get("ingredients_text")),
                "ingredient_chars": len((p.get("ingredients_text") or "").strip()),
                "expiry": p.get("expiration_date") or None,
                "labels": p.get("labels_tags") or [],
            }
            for p in products.values()
        ],
        "notes": [
            "Convenience sample of development-time queries, not a random sample of OBF.",
            "Rates describe what the agent saw offline; they do not estimate OBF-wide completeness.",
            "Ingredients shorter than 20 characters or without a separator are counted as unusable.",
            "Placeholders such as 'RH 180' are real cache content and are counted separately.",
            "Zero-result queries are retained: they show free-text Indonesian search is weak.",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"cached queries: {n_queries}, zero-result: {report['zero_result_rate']}")
    print(f"unique products: {n_products}")
    print(f"missing fields: {report['field_missing_rate']}")
    print(f"ingredient quality: {report['ingredient_quality']}")
    print(f"labels present: {labels_any}, halal-tagged: {halal_tagged}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
