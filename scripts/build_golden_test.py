"""Build the untouched test split for intent evaluation.

These queries were written after the rule work on the seed/holdout set. They are
NOT a blind human study: one analyst wrote them and the analyst had seen the
codebase. They still serve as an independent *query* sample because no rule was
changed based on their outcomes. The report must describe them as a
single-analyst post-development test set, not as two-annotator gold data.

Protocol: generate the file, run the evaluator once, freeze it. Do not edit
labels or rules in response to a failure; log the failure instead.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

OUT = Path("eval/golden_intents_test.csv")

# (query, labels, tags)
ROWS: list[tuple[str, str, str]] = [
    # --- product identification
    ("tolong cek nuface fix serum dong", "check_product", ""),
    ("apakah azarine hydrasoothe tersedia di database", "check_product", ""),
    ("aku mau tahu produk ini apa ya, barcode 8998866200123", "check_product", ""),
    ("somethinc ceramide serum masih ada gak", "check_product", ""),
    ("cek produk skin aqua tone up uv essence", "check_product", ""),
    ("emina bright stuff serum ini produk lokal bukan", "check_product", ""),
    ("barcode 8992727001234 produknya apa", "check_product", ""),
    ("avoskin miraculous toner terdaftar gak", "check_product", ""),
    ("hanasui lip cream masih dijual?", "check_product", ""),
    ("tolong identifikasi produk barcode 8999999009876", "check_product", ""),
    ("scarlett body scrub ini asli ga", "check_product", ""),
    ("wardah renew you serum ada gak di database", "check_product", ""),
    ("cek keberadaan skintific 5x ceramide serum", "check_product", ""),
    ("glad2glow centella serum masih produksi?", "check_product", ""),
    ("the originote ceratin moisturizer cek", "check_product", ""),

    # --- halal
    ("halal apa nggak wardah uv shield", "check_product|check_halal", ""),
    ("sertifikat halal azarine sunscreen nomornya berapa", "check_product|check_halal", ""),
    ("emina lip cream sudah bpjph?", "check_product|check_halal", ""),
    ("apakah somethinc niacinamide halal", "check_product|check_halal", ""),
    ("skintific moisturizer kehalalannya gimana", "check_product|check_halal", ""),
    ("tolong cek label halal hanasui", "check_product|check_halal", ""),
    ("carasun sunscreen halal gak sih", "check_product|check_halal", ""),
    ("kahf face wash sertifikat halalnya ada?", "check_product|check_halal", ""),
    ("halal nya npure toner", "check_product|check_halal", ""),
    ("apakah avoskin toner sudah halal", "check_product|check_halal", ""),
    ("apa bedanya halal mui dan bpjph", "check_halal", "generic"),
    ("produk tanpa sertifikat halal boleh dijual?", "check_halal", "generic"),

    # --- BPOM
    ("nomor bpom wardah lightening serum", "check_product|check_bpom", ""),
    ("azarine sunscreen bpom nya berapa", "check_product|check_bpom", ""),
    ("apakah skintific terdaftar bpom", "check_product|check_bpom", ""),
    ("cek izin edar somethinc niacinamide", "check_product|check_bpom", ""),
    ("bpom emina bright stuff serum", "check_product|check_bpom", ""),
    ("hanasui lip cream punya notifikasi bpom?", "check_product|check_bpom", ""),
    ("nomor registrasi bpom kahf toner", "check_product|check_bpom", ""),
    ("glad2glow serum bpom resmi ga", "check_product|check_bpom", ""),
    ("the originote moisturizer sudah bpom belum", "check_product|check_bpom", ""),
    ("cek bpom carasun sunscreen", "check_product|check_bpom", ""),
    ("kalau produk tidak punya bpom apakah ilegal", "check_bpom", "generic"),
    ("bpom itu singkatan dari apa", "check_bpom", "generic"),

    # --- expiry / PAO
    ("expired date wardah uv shield kapan", "check_product|check_expiry", ""),
    ("pao somethinc niacinamide berapa bulan", "check_product|check_expiry", ""),
    ("azarine sunscreen masih bisa dipakai tahun depan?", "check_product|check_expiry", ""),
    ("cek tanggal kadaluarsa skintific moisturizer", "check_product|check_expiry", ""),
    ("emina serum exp nya kapan", "check_product|check_expiry", ""),
    ("kahf face wash umur simpan setelah dibuka", "check_product|check_expiry", ""),
    ("hanasui lip cream expired 2027 masih aman?", "check_product|check_expiry", ""),
    ("avoskin toner pao berapa", "check_product|check_expiry", ""),
    ("apa itu PAO dalam skincare", "check_expiry", "generic"),
    ("kalau tanggal expired sudah lewat tapi belum dibuka masih boleh?", "check_expiry", "generic"),
    ("masa pakai produk setelah dibuka berapa lama", "check_expiry", "generic"),
    ("bedanya expired date dan pao", "check_expiry", "generic"),

    # --- ingredients
    ("kandungan wardah uv shield apa saja", "check_product|check_ingredients", ""),
    ("komposisi azarine sunscreen lengkap", "check_product|check_ingredients", ""),
    ("apakah somethinc niacinamide mengandung alkohol", "check_product|check_ingredients", ""),
    ("bahan aktif skintific 5x ceramide", "check_product|check_ingredients", ""),
    ("emina serum ada paraben gak", "check_product|check_ingredients", ""),
    ("cek fragrance di kahf face wash", "check_product|check_ingredients", ""),
    ("hanasui lip cream mengandung merkuri?", "check_product|check_ingredients", ""),
    ("ingredients avoskin toner", "check_product|check_ingredients", "code_switch"),
    ("glad2glow serum ada centella nya?", "check_product|check_ingredients", ""),
    ("the originote moisturizer aman buat kulit kering", "check_product|check_ingredients", ""),
    ("apa itu niacinamide", "check_ingredients", "generic"),
    ("apakah SLS berbahaya untuk kulit", "check_ingredients", "generic"),
    ("bahan yang harus dihindari untuk kulit sensitif", "check_ingredients", "generic"),
    ("apakah alkohol denat bikin kulit kering", "check_ingredients", "generic"),

    # --- compare
    ("bandingkan wardah uv shield dan azarine sunscreen", "compare", "compare"),
    ("bedanya somethinc niacinamide dan skintific ceramide serum", "compare", "compare"),
    ("mending emina serum atau hanasui serum", "compare", "compare"),
    ("manakah yang lebih aman avoskin atau npure toner", "compare", "compare"),
    ("vs antara carasun dan azarine sunscreen", "compare", "compare"),
    ("compare the originote vs skintific moisturizer", "compare", "compare|code_switch"),
    ("pilih mana kahf face wash atau cetaphil cleanser", "compare", "compare"),
    ("scarlett body lotion dibanding vaseline body lotion", "compare", "compare"),
    ("beda sunscreen biore dan skin aqua", "compare", "compare"),
    ("mana yang lebih bagus glad2glow atau the originote", "compare", "compare"),
    ("bandingin kandungan wardah dan emina sunscreen", "compare", "compare"),
    ("bedanya niacinamide dan retinol", "compare", "compare|generic"),
    ("mending mana toner avoskin atau npure buat jerawat", "compare", "compare"),
    ("somethinc vs skintific vs the originote", "compare", "compare"),

    # --- clarify
    ("tolong cek dong", "clarify", "generic"),
    ("ini aman gak", "clarify", "generic"),
    ("bahan nya gimana", "clarify", "generic"),
    ("bpom nya ada?", "clarify", "generic"),
    ("produk ini halal?", "clarify", "generic"),
    ("recommend skincare buat kulit kering", "clarify", "generic"),
    ("aku bingung mau cek apa", "clarify", "generic"),
    ("yang bagus dong", "clarify", "generic"),
    ("kapan expired nya", "clarify", "generic"),
    ("halal ga sih ini", "clarify", "generic"),
    ("produknya aman ga", "clarify", "generic"),
    ("mohon dicek", "clarify", "generic"),
    ("ada rekomendasi toner?", "clarify", "generic"),
    ("skincare yang cocok buat aku", "clarify", "generic"),
    ("ini produk apa", "clarify", "generic"),

    # --- multi-intent
    ("cek halal dan bpom wardah uv shield", "check_product|check_halal|check_bpom", "multi"),
    ("kandungan dan expired somethinc niacinamide", "check_product|check_ingredients|check_expiry", "multi"),
    ("bpom, halal, pao emina serum", "check_product|check_halal|check_bpom|check_expiry", "multi"),
    ("cek semua wardah uv shield", "check_product|check_halal|check_bpom|check_expiry|check_ingredients", "multi"),
    ("komposisi, halal, bpom, expired azarine sunscreen", "check_product|check_ingredients|check_halal|check_bpom|check_expiry", "multi"),
    ("audit lengkap skintific 5x ceramide", "check_product|check_halal|check_bpom|check_expiry|check_ingredients", "multi"),
    ("halal dan bahan kahf face wash", "check_product|check_halal|check_ingredients", "multi"),
    ("expired dan bpom hanasui lip cream", "check_product|check_bpom|check_expiry", "multi"),
    ("cek produk dan kandungan avoskin toner", "check_product|check_ingredients", "multi"),
    ("halal, bpom, ingredients carasun sunscreen", "check_product|check_halal|check_bpom|check_ingredients", "multi"),

    # --- noisy / typo / code switch
    ("skintific moisturizer aman ga buat kulit berminyak", "check_product|check_ingredients", "code_switch"),
    ("sunscren azarin halal ga", "check_product|check_halal", "typo"),
    ("bpom warda ada ga", "check_product|check_bpom", "typo"),
    ("expired ny somethinc kpn", "check_product|check_expiry", "typo"),
    ("kandungan ny skintific ap aj", "check_product|check_ingredients", "typo"),
    ("pao 12m somethinc artinya apa", "check_product|check_expiry", "code_switch"),
    ("niacinamide somethinc berapa persen", "check_product|check_ingredients", ""),
    ("apakah wardah uv shield mengandung fragrance", "check_product|check_ingredients", "code_switch"),
    ("glad2glow serum komedo ga", "check_product|check_ingredients", ""),
    ("emina serum iritasi ga", "check_product|check_ingredients", ""),
    ("bpom hanasui lip cream masih aktif", "check_product|check_bpom", ""),
    ("halal carasun sunscreen gak", "check_product|check_halal", ""),
    ("bandingin avoskin vs npure toner", "compare", "compare"),
    ("bedanya azarine dan carasun sunscreen", "compare", "compare"),
    ("cek dong produk ini halal apa nggak", "clarify", "generic"),
]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    seen: set[str] = set()
    rows = []
    for text, labels, tags in ROWS:
        text = _clean(text)
        if text.lower() in seen:
            continue
        seen.add(text.lower())
        rows.append(
            {
                "text": text,
                "labels": labels,
                "source": "analyst_test",
                "split": "test",
                "tags": tags,
                "notes": "single-analyst post-development test; not blind",
                "annotator_a": "",
                "annotator_b": "",
            }
        )
    fields = ["text", "labels", "source", "split", "tags", "notes", "annotator_a", "annotator_b"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} rows")


if __name__ == "__main__":
    main()
