from __future__ import annotations

import re
from datetime import datetime
from typing import Any

# Small but practical Indonesian/local brand gazetteer (extendable)
BRANDS: dict[str, list[str]] = {
    "wardah": ["wardah"],
    "emina": ["emina"],
    "somethinc": ["somethinc", "something"],
    "skintific": ["skintific"],
    "azarine": ["azarine"],
    "avoskin": ["avoskin"],
    "scarlett": ["scarlett", "scarlet", "scarlett whitening"],
    "ms glow": ["ms glow", "msglow"],
    "kahf": ["kahf"],
    "npure": ["npure", "n'pure"],
    "glad2glow": ["glad2glow", "g2g", "glad 2 glow"],
    "the originote": ["the originote", "originote"],
    "labore": ["labore"],
    "hanasui": ["hanasui"],
    "whitelab": ["whitelab", "white lab"],
    "carasun": ["carasun"],
    "facetology": ["facetology"],
    "bio beauty lab": ["bio beauty lab", "bbl"],
    "safi": ["safi"],
    "erha": ["erha"],
    "cosrx": ["cosrx"],
    "skin1004": ["skin1004"],
    "nivea": ["nivea"],
    "garnier": ["garnier"],
    "loreal": ["loreal", "l'oreal", "loreal paris"],
    "la roche posay": ["la roche posay", "laroche posay", "lroche"],
    "cetaphil": ["cetaphil"],
    "hadalabo": ["hadalabo", "hada labo", "hada-labo"],
    "ponds": ["ponds", "pond's"],
    "sunscreen": [],  # not a brand
    "biore": ["biore"],
    "innisfree": ["innisfree"],
    "some by mi": ["some by mi", "somebymi"],
    "pyunkang yul": ["pyunkang yul"],
    "laneige": ["laneige"],
    "make over": ["make over", "makeover"],
    "luxcrime": ["luxcrime"],
    "implora": ["implora", "implemor"],
    "viva": ["viva"],
    "pixy": ["pixy"],
    "fanbo": ["fanbo"],
    "rivera": ["rivera"],
    "purbasari": ["purbasari"],
    "marina": ["marina"],
    "citra": ["citra"],
    "vaseline": ["vaseline"],
    "dear me beauty": ["dear me beauty", "dearmebeauty"],
    "true to skin": ["true to skin"],
    "breylee": ["breylee"],
    "oxy": ["oxy"],
    "acnes": ["acnes", "acne's"],
    "skin aqua": ["skin aqua"],
    "banana boat": ["banana boat"],
    "mother of pearl": ["mother of pearl", "mop"],
    "harlette": ["harlette"],
    "elsheskin": ["elsheskin"],
    "dorskin": ["dorskin"],
    "barenbliss": ["barenbliss", "bnb"],
    "simple": ["simple"],
    "olay": ["olay"],
}

# build alias -> canonical
ALIAS_TO_BRAND: dict[str, str] = {}
for canon, aliases in BRANDS.items():
    for a in aliases:
        ALIAS_TO_BRAND[a.lower()] = canon

# sort aliases by length desc for matching
ALIASES_SORTED = sorted(ALIAS_TO_BRAND.keys(), key=len, reverse=True)

STOPWORDS = {
    "cek","check","tolong","dong","apakah","ini","produk","skincare","halal","expired",
    "bahan","komposisi","aman","tidak","ya","untuk","yang","dan","sudah","belum","ada",
    "gak","ga","sih","mau","tau","gimana","status","berapa","bpom","terdaftar","di",
    "apa","aja","saja","kandungan","ingredients","ingredient","review","dong","nya",
    "kah","terus","atau","dengan","sama","vs","bandingkan","bandingin","lebih","mana",
    "buat","kulit","sensitif","bisa","dipakai","pao","exp","date","nomor","izin","edar",
    "sertifikat","sertifikasi","kehalalan","notifikasi","cari","cariin","tolong","lihat",
    "info","detail","analisis","aman?","gak?","ga?","apakah","itu","dari","ke","yg",
    "kalau","kalo","masih","setelah","dibuka","bulan","lama","sekarang","ada?","ada",
    "tolong","please","is","this","product","the","of","and","sudah?","belum?",
    "brand","merek",
    "mengandung","berbahaya","ciri","nya?","dong?","ya?","kan","perlu","reapply",
    "daftar","bikin","original","bukan","logo","resmi","masuk","indonesia","database",
    "keberadaan","boleh","pakai","tahun","depan","umur","simpan","kebuka","dimana",
    "kapan","cara","wajib","cukup","berarti","mengatur","klaim","dicek","saya","aku",
    "punya","beli","palsu","beda","bedanya","vs","banding","compare","mending","pilih",
    "paling","antar","antara","produknya","barang","ku","milik","punyaku",
}

QUESTION_PATTERNS = [
    r"\bapakah\b", r"\bberapa\b", r"\bgimana\b", r"\bbagaimana\b", r"\bkapan\b",
    r"\bapa\b", r"\bmana\b", r"\bkenapa\b",
]

# Explicit compare markers. Weak connectors ("dan", "atau", "dengan") only
# split a query when one of these markers is present or when two brands are
# found in the text.
COMPARE_MARK_RE = re.compile(
    r"\b(?:vs|versus|bandingkan|bandingin|compare|comparein|dibanding|dibandingkan|"
    r"dibandingin|bedanya|beda|mending|pilih\s+mana|mana\s+yang|mana\s+yg)\b",
    re.IGNORECASE,
)


def is_compare_request(text: str) -> bool:
    return bool(COMPARE_MARK_RE.search(str(text or "")))
COMPARE_SPLIT_RE = re.compile(
    r"\b(?:vs|versus|bandingkan|bandingin|compare|comparein|bedanya|beda|dengan|sama|atau|dan)\b|[:,;]",
    re.IGNORECASE,
)
COMPARE_NOISE_RE = re.compile(
    r"^\s*(?:tolong\s+)?(?:bandingkan|bandingin|compare|comparein|bedanya|beda|"
    r"mana\s+yang|mana\s+yg|mending|pilih)\s+",
    re.IGNORECASE,
)
GENERIC_COMPARE_WORDS = {
    "produk", "skincare", "sunscreen", "serum", "moisturizer", "toner", "cleanser",
    "facial", "wash", "cream", "day", "night", "mask", "lip", "body", "lotion",
    "yang", "lebih", "aman", "bagus", "mending", "pilih", "apa", "itu", "ini",
    "3", "2", "dua", "tiga", "bahan", "komposisi", "harga", "mana", "paling",
}

# Product words that do not make a query "specific" on their own.
GENERIC_PRODUCT_WORDS = {
    "produk", "skincare", "sunscreen", "serum", "moisturizer", "toner", "cleanser",
    "facial", "wash", "cream", "day", "night", "mask", "lip", "body", "lotion",
    "sabun", "muka", "wajah", "kosmetik", "makeup", "foundation", "cushion",
    "bedak", "maskara", "liptint", "pelembab", "pelembap", "sunblock",
}

# Ingredient words describe *what* is being asked about, not *which* product.
# A query that only contains these plus generic product words does not
# identify a product.
INGREDIENT_TERMS = {
    "niacinamide", "salicylic", "retinol", "vitamin", "c", "aha", "bha", "pha",
    "hyaluronic", "ceramide", "ceramides", "peptide", "peptides", "azelaic",
    "glycolic", "benzoyl", "arbutin", "tranexamic", "centella", "panthenol",
    "allantoin", "glycerin", "glycerine", "squalane", "collagen", "zinc",
    "paraben", "parabens", "sulfate", "sulphate", "sls", "sles", "merkuri",
    "mercury", "fragrance", "parfum", "pewangi", "alkohol", "alcohol", "denat",
    "comedogenic", "noncomedogenic", "spf", "pa", "uv", "bahan", "bahannya",
    "komposisi", "kandungan", "ingredient", "ingredients", "mengandung",
    "jerawat", "jerawatan", "berjerawat", "komedo", "iritasi", "breakout",
    "hamil", "bumil", "pregnant", "sensitif", "kering", "berminyak",
}

# Filler words that carry no product identity. Without this list a question
# such as "kapan skincare harus dibuang setelah dibuka" looks like it names a
# product because "harus/dibuang" survive stopword removal.
FILLER_WORDS = {
    "harus", "dibuang", "buang", "setelah", "dibuka", "buka", "masih", "boleh",
    "dipakai", "pakai", "bikin", "bikinnya", "kenapa", "gimana", "bagaimana",
    "ngerti", "mengerti", "pengen", "ingin", "original", "asli", "palsu", "kw",
    "tanpa", "logo", "kemasan", "foto", "label", "berarti", "ilegal", "legal",
    "doang", "cukup", "lokal", "jenis", "macam", "tipe", "varian", "ukuran",
    "harga", "mahal", "murah", "beredar", "dijual", "kemarin", "sekarang",
    "nanti", "depan", "lama", "baru", "pernah", "sering", "dapat", "banget",
    "sekali", "juga", "saja", "deh", "nih", "tuh", "kok", "sih", "kah",
    "sertifikat", "sertifikasi", "bpjph", "mui", "kehalalan", "haram", "babi",
    "pork", "non", "halal", "notifikasi", "registrasi", "resmi", "masuk",
    "indonesia", "database", "keberadaan", "bulan", "tahun", "umur", "simpan",
    "tanggal", "lewat", "berlaku", "kadaluarsa", "kedaluwarsa", "expired",
    "mungkin", "apakah", "pengen", "tau", "tahu", "produknya", "barang",
    "persen", "ibu", "bahaya", "berbahaya", "aktif", "nggak", "tidak", "enggak",
    "bagus", "bagusan", "mohon", "mulai", "namanya", "toko", "ceknya", "ngecek",
    "dicek", "periksa", "waktu", "arti", "artinya", "masa", "tulis", "tertulis",
    "tertera", "dihindari", "hindari", "dihindarinya", "rekomendasi", "recommended",
    "recommend", "acne", "prone", "kandungannya", "komposisinya", "bahannya",
    "ingredientsnya", "cirinya", "ciri", "bahan2", "kpn", "brp", "bsa", "stlh",
    "dipake", "dipakai", "sunscren", "malam", "siang", "pagi", "clay", "sheet",
    "sleeping", "peeling", "brightening", "whitening", "hydrating", "soothing",
    "calming", "gentle", "daily", "glowing", "mencerahkan", "melembabkan",
    "januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus",
    "september", "oktober", "november", "desember", "sampai", "hingga",
    "singkatan", "kepanjangan", "tapi", "tetapi", "bingung", "cocok", "cocokan",
    "manakah", "kasih", "kasih tau", "kasi", "tunjukin", "tunjukkan",
    "dalam", "pada", "terhadap", "soal", "mengenai", "menurut", "versi",
    "gak", "ga", "gk", "yah", "ya", "dong", "kan", "lah",
    # Deictic/compare fillers: "bandingkan dengan produk lain" or "bandingkan
    # sama produk tadi" name no product; they refer to the active session product.
    "lain", "tadi", "sebelumnya", "tersebut", "pembanding", "banding",
    # Safety-context words describe the user, not the product.
    "hamil", "bumil", "pregnant", "menyusui", "busui", "breastfeeding",
    "bayi", "balita", "anak", "alergi",
}

SAFETY_CONTEXT_CUES: dict[str, tuple[str, ...]] = {
    "hamil": ("hamil", "bumil", "pregnant"),
    "menyusui": ("menyusui", "busui", "breastfeeding"),
    "bayi": ("bayi", "balita", "anak"),
    "alergi": ("alergi", "sensitif"),
}

FILLER_WORDS.update(
    f"{cue}{suffix}"
    for cues in SAFETY_CONTEXT_CUES.values()
    for cue in cues
    for suffix in ("", "nya", "ku", "mu")
)


def detect_safety_context(text: str) -> list[str]:
    low = str(text or "").lower()
    return [
        label
        for label, cues in SAFETY_CONTEXT_CUES.items()
        if any(re.search(rf"(?<!\w){re.escape(cue)}(?:nya|ku|mu)?(?!\w)", low) for cue in cues)
    ]

BPOM_CODE_RE = re.compile(r"\bna\s?\d{7,}\b", re.IGNORECASE)


def _norm(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"[^\w\s\-+&'/]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


_BARCODE_CUE_RE = re.compile(r"\b(?:barcode|barkode|ean|gtin|kode\s+barang)\b", re.IGNORECASE)
_PRICE_CUE_RE = re.compile(r"\b(?:rp|idr|harga|rupiah|ribu|juta)\b", re.IGNORECASE)
_DATE_CUE_RE = re.compile(r"\b(?:tanggal|tgl|expired|kadaluarsa|kedaluwarsa|lahir|date)\b", re.IGNORECASE)


def _looks_like_date(value: str) -> bool:
    if len(value) != 8 or not value.startswith(("19", "20")):
        return False
    try:
        datetime.strptime(value, "%Y%m%d")
    except ValueError:
        return False
    return True


def extract_barcode(text: str) -> str | None:
    # 7 digits is the shortest code users paste from a BPOM/barcode label in
    # practice; years (4 digits) and money amounts are still excluded.
    source = str(text or "")
    low = source.lower()
    for match in re.finditer(r"\b(\d{7,14})\b", source):
        digits = match.group(1)
        prefix = low[max(0, match.start() - 24):match.start()]
        suffix = low[match.end():match.end() + 24]
        if _BARCODE_CUE_RE.search(prefix):
            return digits
        if _PRICE_CUE_RE.search(prefix + " " + suffix):
            continue
        if _DATE_CUE_RE.search(prefix + " " + suffix) or _looks_like_date(digits):
            continue
        return digits
    return None


def extract_bpom_no(text: str) -> str | None:
    m = BPOM_CODE_RE.search(text)
    if not m:
        return None
    return re.sub(r"\s+", "", m.group(0)).lower()


def _brands_in_text(text: str) -> list[tuple[int, int, str]]:
    """Non-overlapping brand alias occurrences, longest alias first."""
    t = _norm(text)
    found: list[tuple[int, int, str]] = []
    occupied: list[tuple[int, int]] = []
    for alias in ALIASES_SORTED:
        for m in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", t):
            start, end = m.span()
            if any(not (end <= a or start >= b) for a, b in occupied):
                continue
            occupied.append((start, end))
            found.append((start, end, ALIAS_TO_BRAND[alias]))
    return sorted(found)


def extract_brand(text: str) -> str | None:
    """Return the brand that appears first in the text (longest alias wins ties).

    Typos are deliberately *not* resolved here. The entity golden set expects
    abstention on near-miss names (``bpom warda``, ``sunscren azarin``), and
    guessing a brand would turn an unclear query into a confident wrong product
    search. ``suggest_brand`` offers a clarification hint instead.
    """
    found = _brands_in_text(text)
    if not found:
        return None
    return found[0][2]


def suggest_brand(text: str) -> dict[str, Any] | None:
    """Near-miss brand hint for clarifications; never asserted as a match."""
    from agent.tools.brand_match import fuzzy_brand  # local import avoids cycle

    fuzzy = fuzzy_brand(text)
    if not fuzzy:
        return None
    return {
        "brand": fuzzy.brand,
        "alias": fuzzy.alias,
        "matched": fuzzy.matched,
        "ratio": fuzzy.ratio,
    }


def _strip_brand(text: str, brand: str | None) -> str:
    t = _norm(text)
    if not brand:
        return t
    for alias in ALIASES_SORTED:
        if ALIAS_TO_BRAND[alias] == brand:
            t = re.sub(rf"(?<!\w){re.escape(alias)}(?!\w)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def extract_product_name(text: str, brand: str | None = None) -> str | None:
    work = _strip_brand(text, brand)
    tokens = [
        tok
        for tok in work.split()
        if tok not in STOPWORDS and tok not in FILLER_WORDS and len(tok) > 1
    ]
    tokens = [tok for tok in tokens if not (tok.isdigit() and len(tok) < 7)]
    cleaned = " ".join(tokens).strip(" -")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return brand
    if len(cleaned.split()) > 8:
        cleaned = " ".join(cleaned.split()[:8])
    if brand and brand not in cleaned.lower():
        return f"{brand} {cleaned}".strip()
    return cleaned or brand


def _specific_tokens(name: str | None) -> list[str]:
    if not name:
        return []
    out: list[str] = []
    for tok in re.split(r"\s+", name.lower()):
        # Two-letter brand tokens exist (HN, MS). Stopwords/fillers are removed
        # below, so this does not make "cek dong" look like a product.
        if not tok or len(tok) < 2:
            continue
        if tok in GENERIC_PRODUCT_WORDS or tok in STOPWORDS:
            continue
        if tok in FILLER_WORDS or tok in INGREDIENT_TERMS:
            continue
        # Years, dates, sizes and SPF/PA codes identify a check, not a product.
        if tok.isdigit() or re.fullmatch(r"\d+[a-z]{0,3}", tok):
            continue
        # Dates such as 2024-05-01, 10/2025, 2025-11 are not product names.
        digits = sum(ch.isdigit() for ch in tok)
        if digits and digits / len(tok) >= 0.5:
            continue
        if re.fullmatch(r"spf\d*", tok) or re.fullmatch(r"pa\+*", tok):
            continue
        out.append(tok)
    return out


def has_specific_product(text: str, entities: dict[str, Any] | None = None) -> bool:
    """Whether the query identifies a product well enough to search for it."""
    entities = entities or {}
    if entities.get("barcode") or extract_barcode(text):
        return True
    if entities.get("bpom_no") or extract_bpom_no(text):
        return True
    brand = entities.get("brand") if "brand" in entities else extract_brand(text)
    if brand:
        return True
    name = entities.get("product_name")
    if name is None:
        name = extract_product_name(text, brand)
    return len(_specific_tokens(name)) >= 1


def _clean_ref(segment: str) -> str:
    s = COMPARE_NOISE_RE.sub("", segment).strip(" -:;,")
    s = re.sub(r"^(?:produk|skincare)\s+", "", s, flags=re.IGNORECASE)
    return s.strip()


def _add_ref(
    refs: list[dict[str, Any]],
    seen: set[tuple[str | None, str | None]],
    segment: str,
) -> None:
    seg = _clean_ref(segment)
    if not seg:
        return
    barcode = extract_barcode(seg)
    brand = extract_brand(seg)
    name = extract_product_name(seg, brand)
    if barcode:
        key: tuple[str | None, str | None] = (None, barcode)
    else:
        key = (brand, (name or "").lower())
    if key in seen:
        return
    if not barcode and not brand:
        words = [w for w in (name or "").split() if w not in GENERIC_COMPARE_WORDS]
        if len(words) < 2:
            return
    seen.add(key)
    refs.append(
        {
            "raw": seg,
            "brand": brand,
            "product_name": name,
            "barcode": barcode,
        }
    )


def extract_product_refs(text: str) -> list[dict[str, Any]]:
    """Extract product references used by a compare query.

    The function deliberately does not merge two products into one long product
    name. It only splits on weak connectors (``dan``/``atau``/``dengan``) when
    the query has an explicit compare marker or contains two brands.
    """
    raw_text = str(text or "")
    brands = _brands_in_text(raw_text)
    is_compare = bool(COMPARE_MARK_RE.search(raw_text)) or len(brands) >= 2
    if not is_compare:
        return []

    segments = [p.strip() for p in COMPARE_SPLIT_RE.split(raw_text) if p.strip()]
    refs: list[dict[str, Any]] = []
    seen: set[tuple[str | None, str | None]] = set()
    for seg in segments:
        _add_ref(refs, seen, seg)

    # Fallback for "azarine carasun" (two brands without an explicit separator).
    if len(refs) < 2 and len(brands) >= 2:
        refs = []
        seen.clear()
        normalized = _norm(raw_text)
        for idx, (start, _end, _brand) in enumerate(brands):
            next_start = brands[idx + 1][0] if idx + 1 < len(brands) else len(normalized)
            _add_ref(refs, seen, normalized[start:next_start])

    return refs


def extract_entities(text: str) -> dict[str, Any]:
    entities: dict[str, Any] = {}
    barcode = extract_barcode(text)
    if barcode:
        entities["barcode"] = barcode
    bpom_no = extract_bpom_no(text)
    if bpom_no:
        entities["bpom_no"] = bpom_no
    brand = extract_brand(text)
    if brand:
        entities["brand"] = brand
        entities["brand_match"] = "exact"
    else:
        # A near-miss is a clarification hint, not an entity.
        suggestion = suggest_brand(text)
        if suggestion:
            entities["brand_suggestion"] = suggestion
    name = extract_product_name(text, brand)
    if name:
        entities["product_name"] = name

    refs = extract_product_refs(text)
    if refs:
        entities["product_refs"] = refs
        if len(refs) >= 2:
            entities["compare_refs"] = refs
            # A compare query's primary entity is the first product, not a
            # concatenation of both product names.
            entities["brand"] = refs[0].get("brand") or brand
            entities["product_name"] = refs[0].get("product_name") or name

    specific = has_specific_product(text, entities)
    conf = 0.3
    if barcode or bpom_no:
        conf = 0.98
    elif brand and entities.get("product_name") and entities["product_name"] != brand:
        conf = 0.85
    elif brand:
        conf = 0.7
    elif specific:
        conf = 0.55
    # Near-miss brand (e.g. "warda" for "wardah") is a suggestion, not a match.
    # Ask for confirmation instead of resolving the wrong product.
    suggestion = entities.get("brand_suggestion")
    needs_clarification = not specific
    if suggestion and not brand and not barcode and not bpom_no:
        needs_clarification = True
        conf = min(conf, 0.45)
    entities["confidence"] = conf
    entities["needs_clarification"] = needs_clarification
    return entities
