"""Build the human-style entity golden set (v2).

Expectations are written from the query text, not from the extractor output.
Rows include brand, barcode, clarification and compare-reference expectations.
"""

from __future__ import annotations

import csv
from pathlib import Path

OUT = Path("eval/golden_entities.csv")

# id, text, brand, barcode, needs_clarification, min_refs, ref_brands
ROWS: list[tuple[str, str, str, str, str, int, str]] = [
    # brand queries
    ("E001", "cek halal wardah lightening serum", "wardah", "", "false", 0, ""),
    ("E002", "apakah azarine hydrasoothe sunscreen gel sudah bpom", "azarine", "", "false", 0, ""),
    ("E003", "somethinc niacinamide + moisture beet serum udah expired belum", "somethinc", "", "false", 0, ""),
    ("E004", "kandungan niacinamide moisturizer skintific apa aja", "skintific", "", "false", 0, ""),
    ("E005", "scarlett whitening body lotion terdaftar bpom ga", "scarlett", "", "false", 0, ""),
    ("E006", "ms glow red jelly aman gak sih", "ms glow", "", "false", 0, ""),
    ("E007", "msglow day cream vs scarlett day cream", "ms glow", "", "false", 2, "ms glow|scarlett"),
    ("E008", "glad2glow blueberry ceramide moisturizer bagus gak", "glad2glow", "", "false", 0, ""),
    ("E009", "g2g pomegranate brightening serum komedo ga", "glad2glow", "", "false", 0, ""),
    ("E010", "the originote hyalucera moisturizer ada parfum", "the originote", "", "false", 0, ""),
    ("E011", "skin aqua uv moisture milk spf 50 komposisi lengkap", "skin aqua", "", "false", 0, ""),
    ("E012", "npure cica face toner bpom dan halal", "npure", "", "false", 0, ""),
    ("E013", "cosrx low ph good morning gel cleanser ingredients halal bpom", "cosrx", "", "false", 0, ""),
    ("E014", "la roche posay anthelios uvmune 400 aman bahannya", "la roche posay", "", "false", 0, ""),
    ("E015", "hada labo gokujyun toner ada alkohol denat ga", "hadalabo", "", "false", 0, ""),
    ("E016", "cetaphil gentle skin cleanser non comedogenic", "cetaphil", "", "false", 0, ""),
    ("E017", "some by mi yuja niacin serum ingredients list", "some by mi", "", "false", 0, ""),
    ("E018", "innisfree green tea seed serum ingredients", "innisfree", "", "false", 0, ""),
    ("E019", "ponds age miracle komposisinya gimana", "ponds", "", "false", 0, ""),
    ("E020", "biore uv aqua rich watery essence halal?", "biore", "", "false", 0, ""),
    ("E021", "make over powerstay foundation halal ga", "make over", "", "false", 0, ""),
    ("E022", "luxcrime blur and cover two way cake bpom", "luxcrime", "", "false", 0, ""),
    ("E023", "barenbliss cushion halal gak", "barenbliss", "", "false", 0, ""),
    ("E024", "facetology triple care sunscreen ingredients", "facetology", "", "false", 0, ""),
    ("E025", "avoskin miraculous refining toner halal bpom", "avoskin", "", "false", 0, ""),
    ("E026", "kahf soothing and calming face toner exp date", "kahf", "", "false", 0, ""),
    ("E027", "whitelab brightening face serum aman", "whitelab", "", "false", 0, ""),
    ("E028", "carasun solar smart uv protector halal", "carasun", "", "false", 0, ""),
    ("E029", "hanasui mattedorable lip cream bpom", "hanasui", "", "false", 0, ""),
    ("E030", "labore sensitive skin care biomerepair barrier revive cream", "labore", "", "false", 0, ""),
    ("E031", "skin1004 centella ampoule exp nya dimana", "skin1004", "", "false", 0, ""),
    ("E032", "dear me beauty skin barrier sunscreen halal", "dear me beauty", "", "false", 0, ""),
    ("E033", "true to skin mugwort triacne essence ingredients", "true to skin", "", "false", 0, ""),
    ("E034", "erha truwhite brightening facial wash bpom", "erha", "", "false", 0, ""),
    ("E035", "viva milk cleanser bengkuang bpom ada", "viva", "", "false", 0, ""),
    ("E036", "garnier micellar pink water halal tidak", "garnier", "", "false", 0, ""),
    ("E037", "safi body lotion bpom dan halal", "safi", "", "false", 0, ""),
    ("E038", "purbasari lulur mandi ada izin edar bpom kah", "purbasari", "", "false", 0, ""),
    ("E039", "emina bright stuff serum halal ga", "emina", "", "false", 0, ""),
    ("E040", "wardah uv shield sunscreen expired kapan", "wardah", "", "false", 0, ""),

    # brand typo / alias
    ("E041", "sunscren azarin halal ga", "", "", "true", 0, ""),
    ("E042", "bpom warda ada ga", "", "", "true", 0, ""),
    ("E043", "halal gk kahf", "kahf", "", "false", 0, ""),
    ("E044", "scarlet whitening body lotion bpom", "scarlett", "", "false", 0, ""),
    ("E045", "msglow red jelly aman", "ms glow", "", "false", 0, ""),
    ("E046", "hada-labo gokujyun premium lotion", "hadalabo", "", "false", 0, ""),
    ("E047", "loreal paris micellar water halal", "loreal", "", "false", 0, ""),
    ("E048", "laroche posay sunscreen bpom", "la roche posay", "", "false", 0, ""),
    ("E049", "n'pure centella toner ingredients", "npure", "", "false", 0, ""),
    ("E050", "somebymi yuja serum ingredients", "some by mi", "", "false", 0, ""),

    # barcode
    ("E051", "cek barcode 8997209270032", "", "8997209270032", "false", 0, ""),
    ("E052", "8993137701341", "", "8993137701341", "false", 0, ""),
    ("E053", "produk dengan barcode 8999999001234 halal?", "", "8999999001234", "false", 0, ""),
    ("E054", "barcode 12345678 ini produk apa", "", "12345678", "false", 0, ""),
    ("E055", "cek 8991234567890 bpom", "", "8991234567890", "false", 0, ""),
    ("E056", "barcode 00000000", "", "00000000", "false", 0, ""),
    ("E057", "8997209270032 halal gak", "", "8997209270032", "false", 0, ""),
    ("E058", "nomor barcode produk ini 8993137701341", "", "8993137701341", "false", 0, ""),
    ("E059", "cek produk 8991111111111", "", "8991111111111", "false", 0, ""),
    ("E060", "barcode nya 8992222222222 ingredients", "", "8992222222222", "false", 0, ""),

    # vague / clarify
    ("E061", "cek", "", "", "true", 0, ""),
    ("E062", "aman gak", "", "", "true", 0, ""),
    ("E063", "bpom?", "", "", "true", 0, ""),
    ("E064", "ini produk apa ya", "", "", "true", 0, ""),
    ("E065", "halal ga", "", "", "true", 0, ""),
    ("E066", "produk ini aman?", "", "", "true", 0, ""),
    ("E067", "bahan nya aman gak", "", "", "true", 0, ""),
    ("E068", "expired nya kapan", "", "", "true", 0, ""),
    ("E069", "mohon dicek ya", "", "", "true", 0, ""),
    ("E070", "ada yang bagus ga", "", "", "true", 0, ""),

    # compare references
    ("E071", "bandingkan azarine sunscreen dan carasun sunscreen", "azarine", "", "false", 2, "azarine|carasun"),
    ("E072", "bandingin skintific dan somethinc moisturizer", "skintific", "", "false", 2, "skintific|somethinc"),
    ("E073", "bedanya emina serum sama scarlett serum apa", "emina", "", "false", 2, "emina|scarlett"),
    ("E074", "vs kan azarine vs carasun sunscreen", "azarine", "", "false", 2, "azarine|carasun"),
    ("E075", "scarlett body lotion vs vaseline body lotion", "scarlett", "", "false", 2, "scarlett|vaseline"),
    ("E076", "bandingin 3 produk: wardah, emina, hanasui", "wardah", "", "false", 3, "wardah|emina|hanasui"),
    ("E077", "wardah vs emina vs scarlett body lotion", "wardah", "", "false", 3, "wardah|emina|scarlett"),
    ("E078", "somethinc niacinamide vs avoskin toner", "somethinc", "", "false", 2, "somethinc|avoskin"),
    ("E079", "compare kahf face wash dengan cetaphil cleanser", "kahf", "", "false", 2, "kahf|cetaphil"),
    ("E080", "beda sunscreen biore sama skin aqua", "biore", "", "false", 2, "biore|skin aqua"),
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["id", "text", "brand", "barcode", "needs_clarification", "min_refs", "ref_brands"]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        for row in ROWS:
            writer.writerow(row)
    print(f"wrote {OUT}: {len(ROWS)} rows")


if __name__ == "__main__":
    main()
