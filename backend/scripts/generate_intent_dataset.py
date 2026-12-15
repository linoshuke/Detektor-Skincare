from __future__ import annotations

import csv
import random
from pathlib import Path

random.seed(42)

OUT = Path("data/intent_dataset.csv")

BRANDS = ["wardah", "emina", "somethinc", "skintific", "azarine", "avoskin", "scarlett", "ms glow", "kahf", "nivea", "garnier", "cosrx"]
PRODUCTS = ["sunscreen", "serum", "moisturizer", "toner", "facial wash", "cleanser", "lip balm", "essence", "micellar water", "night cream"]
NAMES = [f"{b} {p}" for b in BRANDS for p in PRODUCTS[:6]] + [
    "wardah uv shield", "emina bright stuff", "somethinc niacinamide", "azarine hydrasoothe sunscreen", "skintific 5x ceramide"
]

TEMPLATES = {
    "check_product": [
        "cek produk {name}",
        "tolong cek {name}",
        "info produk {name}",
        "apakah {name} aman dipakai",
        "review produk {name}",
        "dong cek skincare {name}",
        "saya mau cek {name}",
        "cek detail {name}",
        "lihat produk {name}",
        "analisis produk {name}",
    ],
    "check_halal": [
        "apakah {name} halal",
        "cek halal {name}",
        "{name} sudah bersertifikat halal belum",
        "status halal {name} gimana",
        "tolong cek sertifikat halal {name}",
        "apakah produk {name} punya sertifikat bpjph",
        "cek kehalalan {name}",
        "halal ga sih {name}",
        "mau tau halal atau tidak {name}",
        "sertifikat halal {name} ada tidak",
    ],
    "check_expiry": [
        "apakah {name} sudah expired",
        "cek kadaluarsa {name}",
        "expired date {name}",
        "masa berlaku {name} sampai kapan",
        "cek pao {name}",
        "apakah {name} masih aman dari segi expired",
        "produk {name} kadaluarsa belum",
        "cek tanggal kedaluwarsa {name}",
        "berapa lama pao {name}",
        "apakah {name} sudah lewat masa pakai",
    ],
    "check_ingredients": [
        "cek kandungan {name}",
        "bahan apa saja di {name}",
        "komposisi {name} apa",
        "apakah ada alkohol di {name}",
        "ingredients {name}",
        "cek bahan berbahaya di {name}",
        "kandungan {name} aman gak",
        "ada fragrance gak di {name}",
        "analisis komposisi {name}",
        "lihat daftar bahan {name}",
    ],
    "check_bpom": [
        "cek bpom {name}",
        "apakah {name} terdaftar di bpom",
        "nomor bpom {name} berapa",
        "izin edar {name}",
        "cek notifikasi bpom {name}",
        "apakah {name} sudah punya izin edar",
        "bpom nya {name} ada?",
        "cari nomor notifikasi {name}",
    ],
    "compare": [
        "bandingkan {name} dan {name2}",
        "mana yang lebih aman {name} atau {name2}",
        "compare {name} vs {name2}",
        "beda {name} dengan {name2} apa",
        "mending {name} atau {name2}",
    ],
}

# Multi-intent templates
MULTI = [
    ("cek halal dan expired {name}", ["check_halal", "check_expiry", "check_product"]),
    ("apakah {name} halal dan aman bahannya", ["check_halal", "check_ingredients", "check_product"]),
    ("cek komposisi dan bpom {name}", ["check_ingredients", "check_bpom", "check_product"]),
    ("cek {name} halal expired bahan", ["check_product", "check_halal", "check_expiry", "check_ingredients"]),
    ("apakah {name} aman, halal, dan terdaftar bpom", ["check_product", "check_halal", "check_bpom", "check_ingredients"]),
    ("cek kandungan dan tanggal expired {name}", ["check_ingredients", "check_expiry", "check_product"]),
]


def main() -> None:
    rows = []
    for label, templates in TEMPLATES.items():
        for t in templates:
            for name in random.sample(NAMES, k=min(12, len(NAMES))):
                text = t.format(name=name, name2=random.choice(NAMES))
                labels = [label]
                if label != "check_product":
                    # most real queries also imply checking product
                    if random.random() < 0.5:
                        labels = ["check_product", label]
                rows.append({"text": text, "labels": "|".join(dict.fromkeys(labels))})

    # add multi-intent
    for t, labels in MULTI:
        for name in random.sample(NAMES, k=min(15, len(NAMES))):
            text = t.format(name=name)
            rows.append({"text": text, "labels": "|".join(labels)})

    # add generic/no-name queries
    generics = [
        ("cara cek halal kosmetik", "check_halal"),
        ("gimana cek bpom skincare", "check_bpom"),
        ("apa itu pao pada skincare", "check_expiry"),
        ("bahan skincare yang perlu dihindari", "check_ingredients"),
        ("cek produk ini", "check_product"),
    ]
    for text, label in generics:
        rows.append({"text": text, "labels": label})

    random.shuffle(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["text", "labels"])
        w.writeheader()
        w.writerows(rows)
    print(f"rows={len(rows)} -> {OUT}")


if __name__ == "__main__":
    main()
