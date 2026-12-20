from __future__ import annotations

from typing import Any

from agent.context import AgentServices
from agent.schemas import AgentReport, BpomResult, ExpiryResult, HalalResult
from agent.support import halal_with_status, ingredient_status, now, record_match
from agent.tools.expiry import check_expiry, is_expired
from agent.tools.halal import is_public_url


def _halal_status(
    status: str,
    note: str | None,
    raw_url: str | None,
    match: str,
    product: Any,
    valid_until: str | None = None,
) -> tuple[str, str | None, str | None]:
    url = raw_url.strip() if is_public_url(raw_url) else None
    if status != "verified":
        return status, note, url

    if product is None:
        status = "needs_review"
        note = (
            "Produk belum teridentifikasi; record sertifikat tidak bisa "
            "diatribusikan ke produk yang diminta."
        )
    elif match == "none":
        status = "needs_review"
        note = (
            "Record sertifikat yang ditemukan tidak cocok dengan produk terpilih; "
            "jangan dianggap verified."
        )
    elif match == "brand":
        status = "needs_review"
        note = (
            "Record sertifikat hanya cocok di level brand, bukan nama produk; "
            "perlu verifikasi nomor sertifikat untuk varian ini."
        )
    elif match == "unknown":
        status = "needs_review"
        note = (
            "Record sertifikat tidak memuat nama/brand yang cukup untuk "
            "dicocokkan dengan produk terpilih."
        )

    if not url:
        status = "needs_review"
        note = (
            "Nomor sertifikat ada, tetapi API tidak memberi URL record publik "
            "yang valid; status diturunkan ke needs_review."
        )
    elif status == "verified" and is_expired(valid_until):
        status = "cert_expired"
        note = "Masa berlaku sertifikat halal sudah lewat; verifikasi ulang ke sumber resmi."
    return status, note, url


def get_halal(
    product: Any, query: str, report: AgentReport, services: AgentServices
) -> HalalResult:
    results = services.halal.search(query, limit=5)
    chosen = results[0] if results else HalalResult(
        status="not_found", source="ahmadsanusi-halal-api"
    )

    if product and len(results) > 1:
        ranked = sorted(
            results,
            key=lambda result: (
                {"product": 2, "brand": 1, "unknown": 0, "none": -1}[
                    record_match(product, result.product_name, result.brand)
                ],
                result.status == "verified",
            ),
            reverse=True,
        )
        chosen = ranked[0]

    match = record_match(product, chosen.product_name, chosen.brand)
    status, note, url = _halal_status(
        chosen.status, chosen.note, chosen.evidence_url, match, product, chosen.valid_until
    )

    if product and status in ("not_found", "unknown"):
        labels = [str(label).lower() for label in (product.labels or [])]
        if any("halal" in label for label in labels):
            chosen = HalalResult(
                status="label_only",
                product_name=product.name,
                brand=product.brand,
                issuer="label_on_pack (OpenBeautyFacts)",
                source="openbeautyfacts-label",
                note=(
                    "Indikasi label halal pada data OBF; bukan bukti sertifikat BPJPH. "
                    "Perlu verifikasi nomor sertifikat."
                ),
                fetched_at=product.fetched_at,
                cache_age_s=product.cache_age_s,
            )
            url = None
        else:
            chosen = halal_with_status(chosen, status, note, url)
    else:
        chosen = halal_with_status(chosen, status, note, url)

    services.evidence.add(
        "halal_status",
        {
            "status": chosen.status,
            "certificate_no": chosen.certificate_no,
            "product_name": chosen.product_name,
            "match": match,
            "valid_until": chosen.valid_until,
        },
        source=chosen.source,
        url=url,
        url_kind="public_record" if url else "api_endpoint",
        fetched_at=chosen.fetched_at,
        cache_age_s=chosen.cache_age_s,
        confidence=0.9 if chosen.status == "verified" else 0.4,
        status=chosen.status,
        note=chosen.note,
    )
    report.halal = chosen
    return chosen


def _bpom_review(
    notification_no: str | None,
    url: str | None,
    product: Any,
    match: str,
    valid_until: str | None = None,
) -> tuple[str, str | None]:
    if not notification_no:
        return "needs_review", "Record BPOM tidak memuat nomor registrasi; perlu dicek manual."
    if not url:
        return (
            "needs_review",
            "Nomor registrasi ada, tetapi API tidak memberi URL record publik; "
            "status diturunkan ke needs_review.",
        )
    if product is None:
        return (
            "needs_review",
            "Produk belum teridentifikasi; nomor registrasi tidak bisa "
            "diatribusikan ke produk yang diminta.",
        )
    if match == "none":
        return (
            "needs_review",
            "Record BPOM yang ditemukan tidak cocok dengan produk terpilih; "
            "jangan dianggap verified.",
        )
    if match == "brand":
        return (
            "needs_review",
            "Record BPOM hanya cocok di level brand, bukan nama produk; "
            "perlu verifikasi nomor registrasi varian ini.",
        )
    if match == "unknown":
        return (
            "needs_review",
            "Record BPOM tidak memuat nama/brand yang cukup untuk "
            "dicocokkan dengan produk terpilih.",
        )
    if is_expired(valid_until):
        return "needs_review", "Masa berlaku izin edar sudah lewat; verifikasi ulang ke sumber resmi."
    return "verified", None


def get_bpom(
    product: Any, query: str, report: AgentReport, services: AgentServices
) -> BpomResult:
    items = services.halal.search_bpom(query, limit=5)
    meta: dict[str, Any] = {}
    if items and isinstance(items[0], dict):
        meta = items[0].get("_meta") or {}

    record_items = [item for item in items if isinstance(item, dict)]
    chosen_item = None
    if product and len(record_items) > 1:
        ranked = sorted(
            record_items,
            key=lambda item: {
                "product": 2,
                "brand": 1,
                "unknown": 0,
                "none": -1,
            }[
                record_match(
                    product,
                    item.get("nama_produk") or item.get("product_name"),
                    item.get("merk") or item.get("brand"),
                )
            ],
            reverse=True,
        )
        chosen_item = ranked[0]
    chosen_item = chosen_item or (record_items[0] if record_items else None)

    raw_status = str((chosen_item or {}).get("status") or "")
    if chosen_item and raw_status not in ("not_found", "needs_review", "unknown"):
        notification_no = str(
            chosen_item.get("nomor_reg")
            or chosen_item.get("nie")
            or chosen_item.get("notification_no")
            or ""
        ) or None
        name = chosen_item.get("nama_produk") or chosen_item.get("product_name")
        brand = chosen_item.get("merk") or chosen_item.get("brand")
        raw_url = chosen_item.get("url") or chosen_item.get("link")
        url = str(raw_url).strip() if is_public_url(raw_url) else None
        match = record_match(product, name, brand)
        valid_until = chosen_item.get("valid_until") or chosen_item.get("masa_berlaku")
        status, note = _bpom_review(notification_no, url, product, match, valid_until)

        bpom = BpomResult(
            status=status,
            notification_no=notification_no,
            product_name=name,
            brand=brand,
            registrant=chosen_item.get("pendaftar") or chosen_item.get("registrant"),
            valid_until=valid_until,
            source="bpom-api",
            evidence_url=url,
            note=note,
            fetched_at=meta.get("fetched_at"),
            cache_age_s=meta.get("cache_age_s"),
            raw=chosen_item,
        )
    else:
        note = chosen_item.get("note") if chosen_item else "Tidak ada hasil BPOM."
        status = "not_found" if chosen_item and chosen_item.get("status") == "not_found" else "unknown"
        if "belum diisi" in str(note).lower() or "dilewati" in str(note).lower():
            status = "unknown"
        bpom = BpomResult(
            status=status,
            source="bpom-api",
            note=str(note),
            fetched_at=meta.get("fetched_at"),
            cache_age_s=meta.get("cache_age_s"),
        )

    url = bpom.evidence_url
    services.evidence.add(
        "bpom_status",
        {
            "status": bpom.status,
            "notification_no": bpom.notification_no,
            "valid_until": bpom.valid_until,
        },
        source=bpom.source,
        url=url,
        url_kind="public_record" if url else "api_endpoint",
        fetched_at=bpom.fetched_at,
        cache_age_s=bpom.cache_age_s,
        confidence=0.9 if bpom.status == "verified" else 0.4,
        status=bpom.status,
        note=bpom.note,
    )
    report.bpom = bpom
    return bpom


def get_ingredients(product: Any, report: AgentReport, services: AgentServices) -> list:
    user_text = str(services.user_data.get("ingredients_text") or "").strip()
    text = user_text or (product.ingredients_text if product else None)
    if not text:
        report.missing_data.append("komposisi_tidak_tersedia")
        services.evidence.add(
            "ingredient_analysis",
            {"count": 0, "reason": "komposisi_tidak_tersedia"},
            source="product-data",
            url=product.source_url if product else None,
            url_kind="product_page" if product and product.source_url else "none",
            fetched_at=product.fetched_at if product else None,
            cache_age_s=product.cache_age_s if product else None,
            confidence=0.0,
            status="insufficient_data",
            note="Komposisi tidak tersedia di data produk.",
        )
        return []

    result = services.ingredients.analyze(text)
    report.ingredients = result
    unknown = sum(1 for item in result if item.source in ("unknown", "model_low_confidence"))
    status = ingredient_status(result)
    confidence = {
        "insufficient_data": 0.1 if not result else 0.2,
        "needs_review": 0.5,
        "verified": 0.8,
    }[status]

    services.evidence.add(
        "ingredient_analysis",
        {
            "count": len(result),
            "unknown_or_low_confidence": unknown,
            "unknown_ratio": round(unknown / max(len(result), 1), 3),
            "flags": sorted({flag for item in result for flag in item.flags}),
        },
        source="user_input" if user_text else "local-ingredient-model",
        url=None if user_text else "https://static.openbeautyfacts.org/data/taxonomies/ingredients.json",
        url_kind="user_input" if user_text else "taxonomy",
        fetched_at=now() if user_text else (product.fetched_at if product else None),
        cache_age_s=0 if user_text else (product.cache_age_s if product else None),
        confidence=0.7 if user_text else confidence,
        status="label_only" if user_text else status,
        note=(
            "Komposisi diketik user; belum diverifikasi terhadap label fisik."
            if user_text
            else (
                f"Fungsi bahan dari KB OBF + model lokal "
                f"({unknown}/{len(result)} nama belum yakin); bukan klaim medis."
            )
        ),
    )
    return result


def get_expiry(product: Any, report: AgentReport, services: AgentServices) -> ExpiryResult:
    exp = product.expiration_date if product else None
    pao = product.period_after_opening if product else None
    if services.user_data.get("expiry"):
        exp = services.user_data["expiry"]
    if services.user_data.get("pao"):
        pao = services.user_data["pao"]
    user_supplied = bool(services.user_data.get("expiry") or services.user_data.get("pao"))

    result = check_expiry(exp, pao)
    report.expiry = result
    if result.status == "unknown":
        report.missing_data.append("tanggal_expired_tidak_tersedia")

    services.evidence.add(
        "expiry_status",
        {"status": result.status, "expiration_date": exp, "pao": pao},
        source="user_input" if user_supplied else "product-data",
        url=product.source_url if product and not user_supplied else None,
        url_kind=(
            "user_input"
            if user_supplied
            else ("product_page" if product and product.source_url else "none")
        ),
        fetched_at=now() if user_supplied else (product.fetched_at if product else None),
        cache_age_s=0 if user_supplied else (product.cache_age_s if product else None),
        confidence=0.9 if result.status in ("ok", "expired") else 0.2,
        status=result.status,
        note=result.note,
    )
    return result
