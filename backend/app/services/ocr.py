from __future__ import annotations

import hashlib
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from io import BytesIO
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
    """Invalid user input for OCR (bad image, format, or size)."""


class OcrServiceError(RuntimeError):
    """OCR engine unavailable, failed, or timed out. Details belong in logs only."""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def extract_text(image_path: Path, settings: Settings) -> str:
    default_windows_cmd = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    command = settings.ocr_tesseract_cmd or (
        str(default_windows_cmd) if default_windows_cmd.exists() else "tesseract"
    )
    if not shutil.which(command) and not Path(command).exists():
        raise OcrServiceError("OCR engine is not available")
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
        raise OcrServiceError("OCR engine is not available") from exc
    except pytesseract.TesseractError as exc:
        raise OcrServiceError("OCR engine failed") from exc
    except RuntimeError as exc:
        raise OcrServiceError("OCR engine timed out") from exc


def _flatten_rgb(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _encode_jpeg(image: Image.Image, *, quality: int) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def _compress_image(image: Image.Image, settings: Settings) -> tuple[bytes, int, int]:
    max_dim = max(1, settings.ocr_max_dimension)
    if max(image.size) > max_dim:
        scale = max_dim / max(image.size)
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        image = image.resize(size, Image.Resampling.LANCZOS)
    quality = min(95, max(1, settings.ocr_jpeg_quality))
    max_bytes = max(1, settings.ocr_max_stored_bytes)
    qualities = sorted({quality, 82, 78, 74, 70}, reverse=True)
    data = b""
    for candidate in qualities:
        data = _encode_jpeg(image, quality=min(quality, candidate))
        if len(data) <= max_bytes:
            return data, image.width, image.height
    while len(data) > max_bytes and min(image.size) > 64:
        image = image.resize(
            (max(1, round(image.width * 0.85)), max(1, round(image.height * 0.85))),
            Image.Resampling.LANCZOS,
        )
        data = _encode_jpeg(image, quality=min(quality, 70))
    if len(data) > max_bytes:
        raise OcrError("Image exceeds OCR_MAX_STORED_BYTES")
    return data, image.width, image.height


def save_upload(raw: bytes, *, upload_id: uuid.UUID, settings: Settings) -> dict[str, Any]:
    if not raw:
        raise OcrError("Image is empty")
    if len(raw) > settings.ocr_max_upload_bytes:
        raise OcrError("Image exceeds OCR_MAX_UPLOAD_BYTES")
    try:
        with Image.open(BytesIO(raw)) as source:
            image_format = source.format
            source.verify()
        with Image.open(BytesIO(raw)) as source:
            if image_format not in ALLOWED_FORMATS:
                raise OcrError("Only JPEG, PNG, and WEBP images are allowed")
            if source.width * source.height > settings.ocr_max_pixels:
                raise OcrError("Image exceeds OCR_MAX_PIXELS")
            image = _flatten_rgb(ImageOps.exif_transpose(source))
    except Image.DecompressionBombError as exc:
        raise OcrError("Image exceeds OCR_MAX_PIXELS") from exc
    except OcrError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise OcrError("Invalid image") from exc

    data, width, height = _compress_image(image, settings)
    settings.ocr_upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.ocr_upload_dir / f"{upload_id}.jpg"
    path.write_bytes(data)
    return {
        "path": path,
        "media_type": ALLOWED_FORMATS[image_format],
        "sha256": hashlib.sha256(raw).hexdigest(),
        "original_bytes": len(raw),
        "stored_bytes": len(data),
        "width": width,
        "height": height,
    }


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
    saved = save_upload(raw, upload_id=scan_id, settings=settings)
    path = saved["path"]
    try:
        text = extract_text(path, settings)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {
        "id": scan_id,
        "storage_path": str(path),
        "media_type": saved["media_type"],
        "sha256": saved["sha256"],
        "original_bytes": saved["original_bytes"],
        "stored_bytes": saved["stored_bytes"],
        "width": saved["width"],
        "height": saved["height"],
        "ocr_text": text,
        "extracted": parse_fields(text),
    }
