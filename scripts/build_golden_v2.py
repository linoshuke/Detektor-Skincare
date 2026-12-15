"""Build the v2 golden intent set.

The seed rows come from the original hand/paraphrase set. The holdout rows are
written independently from the synthetic training templates and are labelled
against docs/LABEL_SPEC.md. They are not collected from two independent
annotators yet; the report must say so.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

SEED = Path("eval/golden_intents.csv")
OUT = Path("eval/golden_intents_v2.csv")

# (query, labels, tags)
HOLDOUT: list[tuple[str, str, str]] = [
    # --- product identification / general checks
    ("tolong cek wardah uv shield sunscreen dong", "check_product", ""),
    ("skintific 5x ceramide moisturizer aman buat kulit kering?", "check_product|check_ingredients", "multi"),
    ("aku mau tau kondisi produk avoskin miraculous refining toner", "check_product", ""),
    ("somethinc niacinamide serum masih diproduksi?", "check_product", ""),
    ("cek produk ini ya 8999999001234", "check_product", ""),
    ("emina bright stuff serum bagus gak", "check_product", ""),
    ("scarlett whitening body lotion ada di database gak", "check_product", ""),
    ("the originote hyalucera moisturizer review dong", "check_product", ""),
    ("ms glow red jelly itu produk apa", "check_product", "code_switch"),
    ("glad2glow blueberry serum cek dong", "check_product", ""),
    ("tolong lihat data produk hanasui lip cream", "check_product", ""),
    ("produk dengan barcode 8993137701341 itu apa", "check_product", ""),
    ("barcode 8997209270032 ini produk apa", "check_product", ""),
    ("apakah biore uv aqua rich ada di open beauty facts", "check_product", "code_switch"),
    ("cek keberadaan produk cetaphil gentle skin cleanser", "check_product", ""),
    ("aku pengen tau produk ini original atau bukan", "clarify", "generic"),

    # --- halal
    ("halal gak sih sunscreen azarine", "check_product|check_halal", ""),
    ("sertifikat halal emina bright stuff serum ada?", "check_product|check_halal", ""),
    ("wardah lip cream ini sudah bpjph belum", "check_product|check_halal", ""),
    ("tolong cari nomor sertifikat halal kahf face wash", "check_product|check_halal", ""),
    ("apakah npure centella toner halal", "check_product|check_halal", ""),
    ("aku ragu kehalalan hanasui lip cream", "check_product|check_halal", ""),
    ("cek kehalalan produk somethinc dong", "check_product|check_halal", ""),
    ("scarlett body lotion halal atau tidak", "check_product|check_halal", ""),
    ("skintific moisturizer halal ga ya", "check_product|check_halal", ""),
    ("halal kah produk avoskin", "check_product|check_halal", ""),
    ("mohon cek sertifikasi halal wardah sunscreen", "check_product|check_halal", ""),
    ("halal nya biore uv aqua rich", "check_product|check_halal", ""),
    ("apakah carasun sunscreen sudah halal", "check_product|check_halal", ""),
    ("cek halal + bpom safi body lotion", "check_product|check_halal|check_bpom", "multi"),
    ("label halal di kemasan doang cukup gak", "check_halal", "generic"),
    ("bedanya sertifikat halal mui sama bpjph apa", "check_halal", "generic"),
    ("produk tanpa logo halal berarti haram?", "check_halal", "generic"),
    ("nomor sertifikat halal ini bisa dicek dimana", "check_halal", "generic"),

    # --- BPOM
    ("nomor bpom wardah sunscreen berapa", "check_product|check_bpom", ""),
    ("produk ini terdaftar bpom?", "clarify", "generic"),
    ("cek izin edar bpom skintific 5x ceramide", "check_product|check_bpom", ""),
    ("azarine sunscreen udah punya notifikasi bpom belum", "check_product|check_bpom", ""),
    ("bpom emina bright stuff serum", "check_product|check_bpom", ""),
    ("tolong cek na18201300001 itu produk apa", "check_product|check_bpom", ""),
    ("apakah scarlett body lotion terdaftar di bpom", "check_product|check_bpom", ""),
    ("cari nomor registrasi bpom dari hanasui lip cream", "check_product|check_bpom", ""),
    ("glad2glow serum ada izin edar resmi gak", "check_product|check_bpom", ""),
    ("izin bpom the originote moisturizer", "check_product|check_bpom", ""),
    ("bpom nya masih aktif?", "clarify", "generic"),
    ("cek bpom sekaligus halal ms glow", "check_product|check_halal|check_bpom", "multi"),
    ("produk innisfree ini resmi masuk indonesia?", "check_product|check_bpom", ""),
    ("nomor notifikasi bpom biore uv", "check_product|check_bpom", ""),
    ("apakah kahf toner sudah terdaftar bpom", "check_product|check_bpom", ""),
    ("kalau gak ada bpom berarti produk ilegal?", "check_bpom", "generic"),
    ("cek nomor bpom na18201234567", "check_product|check_bpom", ""),
    ("apakah bpom mengatur klaim non comedogenic", "check_bpom", "generic"),

    # --- expiry / PAO
    ("expired date somethinc niacinamide kapan", "check_product|check_expiry", ""),
    ("produk ini kadaluarsa tahun berapa", "clarify", "generic"),
    ("cek tanggal expired wardah sunscreen", "check_product|check_expiry", ""),
    ("pao skintific moisturizer berapa bulan", "check_product|check_expiry", ""),
    ("emina serum masih bisa dipakai tahun depan?", "check_product|check_expiry", ""),
    ("kapan produk ini harus dibuang setelah dibuka", "check_expiry", "generic"),
    ("apa arti PAO di kemasan skincare", "check_expiry", "generic"),
    ("masa berlaku produk scarlett body lotion", "check_product|check_expiry", ""),
    ("expired tanggal 2025-11 masih aman?", "check_expiry", "generic"),
    ("waktu buka kemarin, sekarang masih boleh dipakai gak", "check_expiry", "generic"),
    ("cek expired hanasui lip cream", "check_product|check_expiry", ""),
    ("umur simpan setelah dibuka berapa lama", "check_expiry", "generic"),
    ("produk the originote expired 2027-01", "check_product|check_expiry", ""),
    ("tanggal kadaluarsa avoskin toner", "check_product|check_expiry", ""),
    ("apakah expired 12/2024 sudah lewat", "check_expiry", "generic"),
    ("kalau PAO 12M artinya apa", "check_expiry", "generic"),
    ("produk sudah dibuka 8 bulan, masih pakai?", "check_expiry", "generic"),
    ("kemasan scarlett gak ada tanggal expirednya, gimana ceknya?", "check_product|check_expiry", "multi"),
    ("bedanya expired date sama pao apa", "check_expiry", "generic"),
    ("udah 2 tahun nyimpen serum emina, masih boleh dipakai?", "check_product|check_expiry", ""),

    # --- ingredients
    ("kandungan lengkap somethinc niacinamide", "check_product|check_ingredients", ""),
    ("serum ini mengandung alkohol?", "clarify", "generic"),
    ("komposisi wardah sunscreen ada paraben gak", "check_product|check_ingredients", ""),
    ("cek bahan skintific 5x ceramide", "check_product|check_ingredients", ""),
    ("apakah azarine sunscreen mengandung fragrance", "check_product|check_ingredients", "code_switch"),
    ("ingredients emina bright stuff serum apa aja", "check_product|check_ingredients", "code_switch"),
    ("ada SLS di facial wash kahf?", "check_product|check_ingredients", "code_switch"),
    ("bahan aktif scarlett body lotion apa", "check_product|check_ingredients", ""),
    ("tolong analisis komposisi hanasui lip cream", "check_product|check_ingredients", ""),
    ("niacinamide nya berapa persen", "clarify", "generic"),
    ("apakah produk ini non comedogenic", "clarify", "generic"),
    ("kandungan the originote hyalucera moisturizer", "check_product|check_ingredients", ""),
    ("cek apakah ada merkuri di produk ini", "clarify", "generic"),
    ("komposisi avoskin toner lengkap", "check_product|check_ingredients", ""),
    ("glad2glow serum mengandung vitamin c?", "check_product|check_ingredients", ""),
    ("bahan biore uv ada alcohol denat gak", "check_product|check_ingredients", ""),
    ("parfum di wardah sunscreen bikin iritasi?", "check_product|check_ingredients", ""),
    ("apakah cetaphil cleanser mengandung sulfate", "check_product|check_ingredients", "code_switch"),
    ("daftar bahan npure centella toner", "check_product|check_ingredients", ""),
    ("komposisi skincare ini aman buat ibu hamil?", "clarify", "generic"),
    ("aku breakout setelah pakai skintific, bahannya ada yang comedogenic?", "check_product|check_ingredients", "code_switch"),
    ("sunscreen wardah spf 50 nya lengkap gak komposisinya?", "check_product|check_ingredients", ""),
    ("apakah ada bahan yang bikin kulit kering di toner ini", "clarify", "generic"),

    # --- compare
    ("mending wardah sunscreen atau azarine sunscreen", "compare", "compare"),
    ("bandingin skintific dan somethinc moisturizer", "compare", "compare"),
    ("bedanya emina serum sama scarlett serum apa", "compare", "compare"),
    ("vs kan azarine vs carasun sunscreen", "compare", "compare"),
    ("mana yang lebih aman buat kulit sensitif: avoskin atau npure", "compare", "compare"),
    ("tolong bandingkan harga dan bahan hanasui vs emina lip cream", "compare", "compare"),
    ("scarlett body lotion vs vaseline body lotion", "compare", "compare"),
    ("compare kahf face wash dengan cetaphil cleanser", "compare", "compare|code_switch"),
    ("beda sunscreen biore sama skin aqua", "compare", "compare"),
    ("pilih mana antara glad2glow dan the originote moisturizer", "compare", "compare"),
    ("bandingin 3 produk: wardah, emina, hanasui", "compare", "compare"),
    ("wardah vs emina vs scarlett body lotion", "compare", "compare"),
    ("somethinc niacinamide vs avoskin toner", "compare", "compare"),
    ("mana bpom dan halal yang lebih jelas: skintific atau somethinc", "compare", "compare|multi"),
    ("beda ingredients azarine dan carasun", "compare", "compare|code_switch"),
    ("comparein skintific sm somethinc dong", "compare", "compare|typo"),
    ("bedanya niacinamide dan vitamin c apa", "compare", "compare|generic"),
    ("mending mana toner avoskin atau npure buat jerawat", "compare", "compare"),

    # --- clarify / vague
    ("cek dong", "clarify", "generic"),
    ("halal ga", "clarify", "generic"),
    ("produk ini aman?", "clarify", "generic"),
    ("bpom nya gimana", "clarify", "generic"),
    ("tolong cek skincare ini", "clarify", "generic"),
    ("ada yang bagus ga", "clarify", "generic"),
    ("expired nya kapan", "clarify", "generic"),
    ("bahan nya aman gak", "clarify", "generic"),
    ("bpom dan halal?", "clarify", "generic"),
    ("mohon dicek ya", "clarify", "generic"),
    ("produk lokal yang recommended buat acne prone", "clarify", "generic"),
    ("aku harus mulai dari mana buat cek skincare", "clarify", "generic"),

    # --- multi-intent, full audits
    ("cek kandungan, halal, bpom, dan expired somethinc niacinamide", "check_product|check_ingredients|check_halal|check_bpom|check_expiry", "multi"),
    ("halal dan bahan wardah sunscreen", "check_product|check_halal|check_ingredients", "multi"),
    ("bpom sama expired carasun sunscreen", "check_product|check_bpom|check_expiry", "multi"),
    ("komposisi dan pao avoskin toner", "check_product|check_ingredients|check_expiry", "multi"),
    ("sertifikat halal dan nomor bpom hanasui lip cream", "check_product|check_halal|check_bpom", "multi"),
    ("cek produk, bahan, halal, bpom, expired skintific", "check_product|check_ingredients|check_halal|check_bpom|check_expiry", "multi"),
    ("halal, bpom, ingredients biore uv", "check_product|check_halal|check_bpom|check_ingredients", "multi|code_switch"),
    ("expired dan komposisi the originote", "check_product|check_expiry|check_ingredients", "multi"),
    ("bpom + halal + pao emina serum", "check_product|check_halal|check_bpom|check_expiry", "multi"),
    ("semua cek ya: wardah sunscreen", "check_product|check_halal|check_bpom|check_ingredients|check_expiry", "multi"),
    ("cek halal, bpom, bahan, tanggal expired azarine", "check_product|check_halal|check_bpom|check_ingredients|check_expiry", "multi"),
    ("tolong audit lengkap produk cetaphil cleanser", "check_product|check_halal|check_bpom|check_ingredients|check_expiry", "multi"),
    ("apakah produk ini halal, bpom, dan masih berlaku", "clarify", "generic|multi"),

    # --- noisy / typo / code-switch
    ("sunscren azarin halal ga", "check_product|check_halal", "typo"),
    ("skintific moisturizer aman ga sih buat muka berminyak", "check_product|check_ingredients", "code_switch"),
    ("brp lama serum bsa dipake stlh dibuka", "check_expiry", "typo|generic"),
    ("kandungan ny somethinc ap aj", "check_product|check_ingredients", "typo"),
    ("bpom warda ada ga", "check_product|check_bpom", "typo"),
    ("halal gk kahf", "check_product|check_halal", "typo"),
    ("expired nya kpn", "clarify", "typo|generic"),
    ("bahan2 nya apa aja", "clarify", "typo|generic"),
    ("produk somethinc yang aku beli gak ada bpom, palsu bukan?", "check_product|check_bpom", "code_switch"),
    ("di bpom namanya beda sama di toko, kenapa?", "check_bpom", "generic"),

    # --- product-specific single checks (natural support queries)
    ("cek wardah lightening serum", "check_product", ""),
    ("apakah wardah lightening serum mengandung alkohol", "check_product|check_ingredients", ""),
    ("bpom wardah lightening serum", "check_product|check_bpom", ""),
    ("expired wardah lightening serum", "check_product|check_expiry", ""),
    ("halal wardah lightening serum", "check_product|check_halal", ""),
    ("avoskin toner bpom", "check_product|check_bpom", ""),
    ("kandungan avoskin toner", "check_product|check_ingredients", ""),
    ("expired avoskin toner", "check_product|check_expiry", ""),
    ("halal avoskin toner", "check_product|check_halal", ""),
    ("skintific 5x ceramide bpom", "check_product|check_bpom", ""),
    ("skintific 5x ceramide ingredients", "check_product|check_ingredients", "code_switch"),
    ("pao skintific 5x ceramide", "check_product|check_expiry", "code_switch"),
    ("halal skintific 5x ceramide", "check_product|check_halal", ""),
    ("somethinc niacinamide bpom", "check_product|check_bpom", ""),
    ("somethinc niacinamide ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired somethinc niacinamide", "check_product|check_expiry", ""),
    ("halal somethinc niacinamide", "check_product|check_halal", ""),
    ("emina bright stuff bpom", "check_product|check_bpom", ""),
    ("emina bright stuff ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired emina bright stuff", "check_product|check_expiry", ""),
    ("halal emina bright stuff", "check_product|check_halal", ""),
    ("scarlett body lotion bpom", "check_product|check_bpom", ""),
    ("scarlett body lotion ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired scarlett body lotion", "check_product|check_expiry", ""),
    ("halal scarlett body lotion", "check_product|check_halal", ""),
    ("hanasui lip cream bpom", "check_product|check_bpom", ""),
    ("hanasui lip cream ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired hanasui lip cream", "check_product|check_expiry", ""),
    ("halal hanasui lip cream", "check_product|check_halal", ""),
    ("kahf face wash bpom", "check_product|check_bpom", ""),
    ("kahf face wash ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired kahf face wash", "check_product|check_expiry", ""),
    ("halal kahf face wash", "check_product|check_halal", ""),
    ("azarine sunscreen bpom", "check_product|check_bpom", ""),
    ("azarine sunscreen ingredients", "check_product|check_ingredients", "code_switch"),
    ("expired azarine sunscreen", "check_product|check_expiry", ""),
    ("halal azarine sunscreen", "check_product|check_halal", ""),
]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    seed_rows = []
    if SEED.exists():
        with SEED.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if not row.get("text"):
                    continue
                # v2 normalizes legacy seed rows to LABEL_SPEC 2.3: `compare`
                # stands alone. Old rows sometimes combined it with
                # check_ingredients/check_halal; that contradicted the spec.
                labels = row["labels"].strip()
                if "compare" in {x.strip() for x in labels.split("|")}:
                    labels = "compare"
                seed_rows.append(
                    {
                        "text": _clean(row["text"]),
                        "labels": labels,
                        "source": (row.get("source") or "manual").strip(),
                        "split": "seed",
                        "tags": "",
                        "notes": "",
                        "annotator_a": "",
                        "annotator_b": "",
                    }
                )

    seen = {_clean(r["text"]).lower() for r in seed_rows}
    holdout_rows = []
    for text, labels, tags in HOLDOUT:
        text = _clean(text)
        if text.lower() in seen:
            continue
        seen.add(text.lower())
        holdout_rows.append(
            {
                "text": text,
                "labels": labels,
                "source": "analyst_holdout",
                "split": "holdout",
                "tags": tags,
                "notes": "single-analyst holdout; needs second annotator",
                "annotator_a": "",
                "annotator_b": "",
            }
        )

    rows = seed_rows + holdout_rows
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["text", "labels", "source", "split", "tags", "notes", "annotator_a", "annotator_b"]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {OUT}: seed={len(seed_rows)} holdout={len(holdout_rows)} total={len(rows)}")


if __name__ == "__main__":
    main()
