"""Build a 200-row INCI corpus from real cached OBF ingredient lists plus the
Behoss curated ingredient table.

Why two strata:
- `obf_cache` is messy, real Open Beauty Facts data (OCR noise, missing commas).
- `behoss` is a curated ingredient reference (clean INCI names).

Coverage must be reported per stratum. A single blended number would hide the
fact that OBF Indonesian data is sparse and noisy.
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from pathlib import Path

CACHE = Path("data/cache/http_cache.db")
BEHOSS = Path("data/behoss_ingredients.json")
OUT = Path("eval/inci_corpus.csv")

SPLIT_RE = re.compile(r"[,;•·|\n\r]+")
CLEAN_RE = re.compile(r"[^A-Za-z0-9\-\s/']+")
GARBAGE_STARTS = {
    "ah", "dan", "atau", "dengan", "untuk", "dari", "pada", "yang", "ini",
    "from", "about", "for", "with", "the", "and", "of",
}


def _clean(name: str) -> str:
    name = name.strip().lower()
    name = re.sub(r"\([^)]*\)", " ", name)
    name = name.replace("_", " ")
    name = CLEAN_RE.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" -'")
    return name


def _usable(name: str) -> bool:
    if not (3 <= len(name) <= 90):
        return False
    words = name.split()
    if not words or len(words) > 10:
        return False
    if words[0] in GARBAGE_STARTS:
        return False
    if name.count(" ") == 0 and len(name) < 4:
        return False
    if sum(ch.isdigit() for ch in name) > len(name) * 0.5:
        return False
    return True


def from_obf(limit: int = 120) -> list[tuple[str, str]]:
    if not CACHE.exists():
        return []
    con = sqlite3.connect(CACHE)
    try:
        rows = con.execute("select value from cache").fetchall()
    finally:
        con.close()
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for (value,) in rows:
        try:
            data = json.loads(value)
        except Exception:
            continue
        for product in data.get("products", []) or []:
            text = product.get("ingredients_text") or product.get("ingredients_text_en") or ""
            if not text:
                continue
            label = product.get("product_name") or product.get("brands") or "unknown"
            for part in SPLIT_RE.split(text):
                name = _clean(part)
                if not _usable(name) or name in seen:
                    continue
                seen.add(name)
                out.append((name, f"obf_cache:{label}"))
                if len(out) >= limit:
                    return out
    return out


def from_behoss(limit: int = 80, exclude: set[str] | None = None) -> list[tuple[str, str]]:
    if not BEHOSS.exists():
        return []
    exclude = exclude or set()
    data = json.loads(BEHOSS.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in data.get("ingredients", []):
        name = _clean(item.get("inci_name") or item.get("slug") or "")
        if not _usable(name) or name in seen or name in exclude:
            continue
        seen.add(name)
        out.append((name, f"behoss:{item.get('slug') or ''}"))
        if len(out) >= limit:
            return out
    return out


def main() -> None:
    obf_rows = from_obf(120)
    behoss_rows = from_behoss(80, exclude={n for n, _ in obf_rows})
    rows = [(n, "obf_cache", s) for n, s in obf_rows] + [
        (n, "behoss", s) for n, s in behoss_rows
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ingredient", "stratum", "source"])
        for name, stratum, source in rows:
            writer.writerow([name, stratum, source])
    print(f"wrote {OUT}: obf={len(obf_rows)} behoss={len(behoss_rows)} total={len(rows)}")


if __name__ == "__main__":
    main()
