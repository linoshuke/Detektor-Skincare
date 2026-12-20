from __future__ import annotations

import hashlib
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import Settings

ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
BPOM_RE = re.compile(r"\bNA\s*\d{7,14}\b", re.IGNORECASE)
PAO_RE = re.compile(r"\b([1-9]|[12]\d|3[06])\s*M\b", re.IGNORECASE)
EXPIRY_RE = re.compile(
    r"\b(?:exp(?:iry)?|kedaluwarsa|kadaluarsa|use\s+before|best\s+before)\s*[:.]?\s*"
    r"((?:20\d{2}|[0-3]?\d)[-/.](?:0?[1-9]|1[0-2])(?:[-/.](?:20\d{2}|[0-3]?\d))?)",
    re.IGNORECASE,
)
INGREDIENTS_RE = re.compile(r"\b(?:ingredients?|inci|komposisi|composition)\s*[:.]?\s*(.+)", re.IGNORECASE)
PRODUCT_LABEL_RE = re.compile(r"^(?:nama\s+)?produk\s*[:.-]?\s*", re.IGNORECASE)
PRODUCT_SKIP_RE = re.compile(
    r"^(?:ingredients?|inci|komposisi|composition|bpom|na\s*\d|exp(?:iry)?|"
    r"kedaluwarsa|kadaluarsa|batch|cara\s+pakai|warning|peringatan|netto|isi)\b",
    re.IGNORECASE,
)
_TESSERACT_LOCK = threading.Lock()


class OcrError(ValueError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def extract_text(image_path: Path, settings: Settings) -> str:
    default_windows_cmd = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    command = settings.ocr_tesseract_cmd or (
        str(default_windows_cmd) if default_windows_cmd.exists() else "tesseract"
    )
    if not shutil.which(command) and not Path(command).exists():
        raise OcrError("Tesseract is not installed or OCR_TESSERACT_CMD is invalid")
    try:
        with Image.open(image_path) as image:
            with _TESSERACT_LOCK:
                pytesseract.pytesseract.tesseract_cmd = command
                return pytesseract.image_to_string(
                    image,
                    lang=settings.ocr_language,
                    config="--psm 6",
                    timeout=settings.ocr_timeout_s,
                ).strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrError("Tesseract is not installed or OCR_TESSERACT_CMD is invalid") from exc
    except pytesseract.TesseractError as exc:
        raise OcrError(f"OCR failed: {exc}") from exc
    except RuntimeError as exc:
        raise OcrError("OCR timed out") from exc


def save_upload(raw: bytes, *, upload_id: uuid.UUID, settings: Settings) -> tuple[Path, str, str]:
    if not raw:
        raise OcrError("Image is empty")
    if len(raw) > settings.ocr_max_upload_bytes:
        raise OcrError("Image exceeds OCR_MAX_UPLOAD_BYTES")
    from io import BytesIO

    try:
        with Image.open(BytesIO(raw)) as source:
            image_format = source.format
            source.verify()
        with Image.open(BytesIO(raw)) as source:
            if image_format not in ALLOWED_FORMATS:
                raise OcrError("Only JPEG, PNG, and WEBP images are allowed")
            if source.width * source.height > settings.ocr_max_pixels:
                raise OcrError("Image exceeds OCR_MAX_PIXELS")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise OcrError("Image exceeds OCR_MAX_PIXELS") from exc
    except OcrError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise OcrError("Invalid image") from exc

    settings.ocr_upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.ocr_upload_dir / f"{upload_id}.jpg"
    image.save(path, format="JPEG", quality=92, optimize=True)
    return path, ALLOWED_FORMATS[image_format], hashlib.sha256(raw).hexdigest()


def _ingredients(text: str) -> str | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        match = INGREDIENTS_RE.search(line)
        if not match:
            continue
        value = match.group(1)
        for next_line in lines[index + 1 : index + 6]:
            if re.match(r"^(?:bpom\b|na\s*\d{7,}|exp(?:iry)?\b|batch\b|cara\s+pakai|warning\b|peringatan\b)", next_line, re.I):
                break
            value = f"{value} {next_line}"
        value = re.sub(r"\s+", " ", value).strip(" .:;,")
        return value if len(value) >= 8 else None
    return None


def _product_candidate(line: str, *, inline: bool) -> str | None:
    value = PRODUCT_LABEL_RE.sub("", line).strip(" .:;,-")
    if not value or len(value) > 100 or PRODUCT_SKIP_RE.match(value):
        return None
    words = re.findall(r"[A-Za-z][A-Za-z0-9+&'/-]*", value)
    if not words:
        return None
    if not inline and len(words) < 2:
        return None
    return value


def _product_name(text: str, brand: str | None) -> str | None:
    if not brand:
        return None
    from agent.tools.entities import ALIAS_TO_BRAND, ALIASES_SORTED

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        alias = next(
            (
                item
                for item in ALIASES_SORTED
                if ALIAS_TO_BRAND[item] == brand
                and re.search(rf"(?<!\w){re.escape(item)}(?!\w)", line, re.IGNORECASE)
            ),
            None,
        )
        if not alias:
            continue
        suffix = re.split(rf"(?<!\w){re.escape(alias)}(?!\w)", line, maxsplit=1, flags=re.IGNORECASE)[1]
        candidate = _product_candidate(suffix, inline=True)
        if candidate:
            return candidate
        for next_line in lines[index + 1 : index + 3]:
            candidate = _product_candidate(next_line, inline=False)
            if candidate:
                return candidate
    return None


def parse_fields(text: str) -> dict[str, str | int | None]:
    from agent.tools.entities import extract_brand

    bpom = BPOM_RE.search(text)
    pao = PAO_RE.search(text)
    expiry = EXPIRY_RE.search(text)
    brand = extract_brand(text)
    return {
        "brand": brand,
        "product_name": _product_name(text, brand),
        "ingredients_text": _ingredients(text),
        "bpom_number": re.sub(r"\s+", "", bpom.group(0)).upper() if bpom else None,
        "expiry": expiry.group(1) if expiry else None,
        "pao_months": int(pao.group(1)) if pao else None,
    }


def scan_upload(raw: bytes, *, settings: Settings) -> dict[str, Any]:
    scan_id = uuid.uuid4()
    path, media_type, sha256 = save_upload(raw, upload_id=scan_id, settings=settings)
    try:
        text = extract_text(path, settings)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {
        "id": scan_id,
        "storage_path": str(path),
        "media_type": media_type,
        "sha256": sha256,
        "ocr_text": text,
        "extracted": parse_fields(text),
    }
