from __future__ import annotations

import csv
import json
from pathlib import Path

import httpx

TAXONOMY_URL = "https://static.openbeautyfacts.org/data/taxonomies/ingredients.json"
OUT_KB = Path("data/ingredients_kb.json")
OUT_CSV = Path("data/ingredients_dataset.csv")


def normalize_label(label: str) -> str:
    label = label.strip().lower()
    if label.startswith("en:"):
        label = label[3:]
    return label.replace("-", "_").replace(" ", "_")


def main() -> None:
    OUT_KB.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading OBF ingredients taxonomy...")
    with httpx.Client(timeout=60.0, headers={"User-Agent": "DetektorSkincare/0.1"}) as client:
        r = client.get(TAXONOMY_URL)
        r.raise_for_status()
        data = r.json()
    print(f"Entries: {len(data)}")

    kb: dict[str, dict] = {}
    rows: list[dict[str, str]] = []

    for key, v in data.items():
        if not isinstance(v, dict):
            continue
        name = (v.get("name") or {}).get("en") or key.replace("en:", "").replace("-", " ")
        name = str(name).strip()
        if not name:
            continue
        funcs_raw = (v.get("inci_functions") or {}).get("en") or ""
        funcs = [normalize_label(x) for x in str(funcs_raw).split(",") if x.strip()]
        desc = (v.get("inci_description") or {}).get("en") or ""
        cas = (v.get("cas") or {}).get("en") or ""
        cosing = (v.get("cosing") or {}).get("en") or ""

        kb[name.lower()] = {
            "name": name,
            "functions": funcs,
            "description": str(desc)[:300],
            "cas": str(cas),
            "cosing": str(cosing),
        }
        if funcs:
            rows.append({"name": name.lower(), "functions": "|".join(funcs)})

    OUT_KB.write_text(json.dumps(kb, ensure_ascii=False), encoding="utf-8")
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "functions"])
        w.writeheader()
        w.writerows(rows)

    print(f"KB: {len(kb)} entries -> {OUT_KB}")
    print(f"Training rows (with functions): {len(rows)} -> {OUT_CSV}")


if __name__ == "__main__":
    main()
