"""Deterministic fakes for offline end-to-end evaluation.

The fakes implement the same public surface the agent uses (``OBFClient``,
``HalalClient``, ``IngredientClassifier``) but never touch the network. Failure
modes (timeout, 401, empty result, malformed payload) are first-class so the
scenario suite can assert graceful degradation.
"""

from __future__ import annotations

import re
from typing import Any

from agent.schemas import HalalResult, IngredientAnalysis, Product

FETCHED_AT = "2026-12-13T00:00:00Z"

_INGREDIENTS = {
    "wardah": "Aqua, Ethylhexyl Methoxycinnamate, Niacinamide, Glycerin, Fragrance, Phenoxyethanol",
    "azarine": "Aqua, Ethylhexyl Methoxycinnamate, Niacinamide, Centella Asiatica Extract, Glycerin, Parfum",
    "somethinc": "Aqua, Niacinamide, Glycerin, Butylene Glycol, Panthenol, Phenoxyethanol",
    "skintific": "Aqua, Ceramide NP, Centella Asiatica Extract, Glycerin, Dimethicone, Phenoxyethanol",
    "emina": "Aqua, Niacinamide, Glycerin, Alcohol Denat, Fragrance, Methylparaben",
    "hanasui": "Aqua, Glycerin, Titanium Dioxide, Iron Oxides, Phenoxyethanol",
    "avoskin": "Aqua, Niacinamide, Centella Asiatica Extract, Glycolic Acid, Glycerin",
    "npure": "Aqua, Centella Asiatica Extract, Glycerin, Panthenol",
    "carasun": "Aqua, Ethylhexyl Methoxycinnamate, Titanium Dioxide, Glycerin, Tocopherol",
    "kahf": "Aqua, Sodium Lauroyl Sarcosinate, Glycerin, Niacinamide, Parfum",
    "originote": "Aqua, Ceramide NP, Glycerin, Squalane, Phenoxyethanol",
    "glad2glow": "Aqua, Centella Asiatica Extract, Niacinamide, Glycerin",
    "msglow": "Aqua, Glycerin, Niacinamide, Fragrance",
}

# brand key -> (barcode, product name, display brand)
_CATALOG_ROWS = [
    ("wardah", "8998866200123", "Wardah UV Shield Aqua Fresh Essence", "Wardah"),
    ("azarine", "8992727001234", "Azarine Hydrasoothe Sunscreen Gel", "Azarine"),
    ("somethinc", "8997209270032", "Somethinc Niacinamide + Moisture Sabi Beet Serum", "Somethinc"),
    ("skintific", "8999999000001", "Skintific 5X Ceramide Barrier Repair Gel", "Skintific"),
    ("emina", "8999999000002", "Emina Bright Stuff Face Serum", "Emina"),
    ("hanasui", "8999999000003", "Hanasui Lip Cream", "Hanasui"),
    ("avoskin", "8999999000004", "Avoskin Miraculous Refining Toner", "Avoskin"),
    ("npure", "8999999000005", "NPURE Centella Asiatica Toner", "NPURE"),
    ("carasun", "8999999000006", "Carasun Solar Smart UV Protector", "Carasun"),
    ("kahf", "8999999000007", "Kahf Gentle Cleanser", "Kahf"),
    ("originote", "8999999000008", "The Originote Ceratin Moisturizer", "The Originote"),
    ("glad2glow", "8999999000009", "Glad2Glow Centella Serum", "Glad2Glow"),
    ("msglow", "8999999000010", "MS Glow Red Jelly", "MS Glow"),
]


def _make_product(
    brand_key: str,
    barcode: str,
    name: str,
    brand: str,
    *,
    ingredients: str | None,
    labels: list[str] | None = None,
    expiration_date: str | None = "2028-12-31",
    period_after_opening: str | None = "12M",
) -> Product:
    return Product(
        barcode=barcode,
        name=name,
        brand=brand,
        ingredients_text=ingredients,
        labels=labels or [],
        categories=["en:skincare"],
        expiration_date=expiration_date,
        period_after_opening=period_after_opening,
        source_url=f"https://world.openbeautyfacts.org/product/{barcode}",
        fetched_at=FETCHED_AT,
        cache_age_s=60,
        data_quality={
            "name": "present" if name else "missing",
            "brand": "present" if brand else "missing",
            "ingredients_text": "present" if ingredients else "missing",
            "expiration_date": "present" if expiration_date else "missing",
        },
        raw={"key": brand_key},
    )


CATALOG: dict[str, Product] = {
    key: _make_product(
        key,
        barcode,
        name,
        brand,
        ingredients=_INGREDIENTS.get(key),
    )
    for key, barcode, name, brand in _CATALOG_ROWS
}


def _tokens(text: str | None) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if len(t) >= 3}


def find_product(query: str | None) -> Product | None:
    q = str(query or "").lower()
    if not q:
        return None
    q_tokens = _tokens(q)
    best: tuple[int, Product] | None = None
    for key, product in CATALOG.items():
        brand_tokens = _tokens(product.brand)
        name_tokens = _tokens(product.name)
        score = 0
        if key in q or (product.brand or "").lower() in q:
            score += 5
        score += 3 * len(brand_tokens & q_tokens)
        score += len(name_tokens & q_tokens)
        if score and (best is None or score > best[0]):
            best = (score, product)
    if best:
        return best[1]
    return None


class FakeOBF:
    """Fake Open Beauty Facts client."""

    base_url = "https://fake.openbeautyfacts.org"

    def __init__(
        self,
        mode: str = "ok",
        *,
        no_ingredients: bool = False,
        expired: bool = False,
        expiry_override: str | None = None,
        no_expiry: bool = False,
        halal_label: bool = False,
        ambiguous: bool = False,
    ):
        self.mode = mode
        self.no_ingredients = no_ingredients
        self.expired = expired
        self.expiry_override = expiry_override
        self.no_expiry = no_expiry
        self.halal_label = halal_label
        self.ambiguous = ambiguous
        self.last_error: str | None = None
        self.calls: list[tuple[str, str]] = []

    # -- helpers
    def _shape(self, product: Product) -> Product:
        update: dict[str, Any] = {}
        if self.no_ingredients:
            update["ingredients_text"] = None
        if self.expired:
            update["expiration_date"] = "2025-01-01"
        if self.expiry_override is not None:
            update["expiration_date"] = self.expiry_override
        if self.no_expiry:
            update["expiration_date"] = None
            update["period_after_opening"] = None
        if self.halal_label:
            update["labels"] = ["en:halal"]
        return product.model_copy(update=update) if update else product

    def _degrade(self, mode: str) -> bool:
        if mode == "error":
            self.last_error = "TimeoutException: simulated OBF timeout"
            return True
        if mode == "empty":
            return True
        return False

    def search(self, query: str, limit: int = 5) -> list[Product]:
        self.calls.append(("search", query))
        if self._degrade(self.mode):
            return []
        if self.mode == "malformed":
            return [Product(name=None, brand=None, ingredients_text=None)]
        product = find_product(query)
        if product is None:
            return []
        product = self._shape(product)
        if self.ambiguous and self.mode == "ok":
            twin = product.model_copy(
                update={
                    "barcode": (product.barcode or "0") + "9",
                    "name": f"{product.name} Bright Series",
                }
            )
            return [product, twin][:limit]
        return [product][:limit]

    def get_by_barcode(self, barcode: str) -> Product | None:
        self.calls.append(("barcode", barcode))
        if self._degrade(self.mode) or self.mode == "missing_barcode":
            return None
        for product in CATALOG.values():
            if product.barcode == str(barcode):
                return self._shape(product)
        return None


class FakeHalal:
    """Fake halal/BPOM API client."""

    def __init__(
        self,
        halal_mode: str = "ok",
        bpom_mode: str = "ok",
    ):
        self.halal_mode = halal_mode
        self.bpom_mode = bpom_mode
        self.calls: list[tuple[str, str]] = []

    def _meta(self) -> dict[str, Any]:
        return {"from_cache": False, "fetched_at": FETCHED_AT, "cache_age_s": 5}

    def search(self, query: str, limit: int = 5) -> list[HalalResult]:
        self.calls.append(("halal", query))
        meta = self._meta()
        mode = self.halal_mode
        if mode == "no_key":
            return [
                HalalResult(
                    status="unknown",
                    source="ahmadsanusi-halal-api",
                    note="HALAL_API_KEY belum diisi; cek sertifikat halal dilewati.",
                    fetched_at=meta["fetched_at"],
                )
            ]
        if mode in ("401", "timeout"):
            return [
                HalalResult(
                    status="unknown",
                    source="ahmadsanusi-halal-api",
                    note=f"Gagal cek halal API: {mode}",
                    fetched_at=meta["fetched_at"],
                )
            ]
        if mode in ("empty", "label_only"):
            return [
                HalalResult(
                    status="not_found",
                    source="ahmadsanusi-halal-api",
                    note="Tidak ada sertifikat halal cocok.",
                    fetched_at=meta["fetched_at"],
                    cache_age_s=meta["cache_age_s"],
                )
            ]

        product = find_product(query)
        if product is None:
            product = CATALOG["wardah"]
        if mode == "no_url":
            # Simulates an overclaiming API/tool: it says "verified" but gives
            # no public record URL. Core must downgrade this on its own.
            return [
                HalalResult(
                    status="verified",
                    product_name=product.name,
                    brand=product.brand,
                    certificate_no="IDM000123456",
                    issuer="BPJPH",
                    valid_until="2028-12-31",
                    source="ahmadsanusi-halal-api",
                    evidence_url=None,
                    fetched_at=meta["fetched_at"],
                    cache_age_s=meta["cache_age_s"],
                    raw={"product_name": product.name, "brand": product.brand},
                )
            ]
        if mode == "mismatch":
            product = CATALOG["somethinc"] if product is not CATALOG["somethinc"] else CATALOG["azarine"]
        name = None if mode == "brand_only" else product.name
        return [
            HalalResult(
                status="verified",
                product_name=name,
                brand=product.brand,
                certificate_no="IDM000123456",
                issuer="BPJPH",
                valid_until="2028-12-31",
                source="ahmadsanusi-halal-api",
                evidence_url="https://halal.example/record/IDM000123456",
                fetched_at=meta["fetched_at"],
                cache_age_s=meta["cache_age_s"],
                raw={"product_name": name, "brand": product.brand},
            )
        ]

    def search_bpom(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        self.calls.append(("bpom", query))
        meta = self._meta()
        mode = self.bpom_mode
        if mode == "no_key":
            return [
                {
                    "status": "unknown",
                    "source": "bpom-api",
                    "note": "HALAL_API_KEY belum diisi; cek BPOM API dilewati.",
                    "_meta": meta,
                }
            ]
        if mode in ("401", "timeout"):
            return [
                {
                    "status": "unknown",
                    "source": "bpom-api",
                    "note": f"Gagal cek BPOM API: {mode}",
                    "_meta": meta,
                }
            ]
        if mode == "empty":
            return [
                {
                    "status": "not_found",
                    "source": "bpom-api",
                    "note": "Tidak ada data BPOM cocok.",
                    "_meta": meta,
                }
            ]

        product = find_product(query)
        if product is None:
            product = CATALOG["wardah"]
        if mode == "mismatch":
            product = CATALOG["azarine"] if product is not CATALOG["azarine"] else CATALOG["somethinc"]
        record = {
            "nama_produk": product.name,
            "merk": product.brand,
            "nomor_reg": "NA11223344567",
            "pendaftar": "PT Contoh Kosmetik",
            "masa_berlaku": "2028-12-31",
            "_meta": meta,
        }
        if mode != "no_url":
            record["url"] = "https://bpom.example/record/NA11223344567"
        return [record]


class FakeIngredients:
    """Small deterministic ingredient analyzer (no model load)."""

    KNOWN = {
        "aqua",
        "glycerin",
        "niacinamide",
        "parfum",
        "fragrance",
        "alcohol denat",
        "methylparaben",
        "phenoxyethanol",
        "centella asiatica extract",
        "titanium dioxide",
        "iron oxides",
        "tocopherol",
        "ceramide np",
        "dimethicone",
        "panthenol",
        "squalane",
        "sodium lauroyl sarcosinate",
        "butylene glycol",
        "ethylhexyl methoxycinnamate",
        "glycolic acid",
    }

    def analyze(self, ingredients_text: str) -> list[IngredientAnalysis]:
        names: list[str] = []
        for raw in re.split(r"[,;]+", str(ingredients_text or "").lower()):
            name = re.sub(r"[^a-z0-9\s\-]+", " ", raw)
            name = re.sub(r"\s+", " ", name).strip()
            if name and name not in names:
                names.append(name)
        out: list[IngredientAnalysis] = []
        for name in names[:100]:
            flags: list[str] = []
            if any(k in name for k in ("parfum", "fragrance", "aroma")):
                flags.append("fragrance/perfuming")
            if "alcohol" in name and not any(
                k in name for k in ("cetyl", "cetearyl", "stearyl", "behenyl")
            ):
                flags.append("alcohol_check")
            if "paraben" in name:
                flags.append("paraben")
            if "sulfate" in name or "sulphate" in name:
                flags.append("sulfate")
            known = name in self.KNOWN
            out.append(
                IngredientAnalysis(
                    name=name,
                    functions=["perfuming"] if "fragrance/perfuming" in flags else [],
                    confidence=0.99 if known else 0.0,
                    flags=flags,
                    source="kb" if known else "unknown",
                )
            )
        return out
