from __future__ import annotations

import io
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from PIL import Image

from app.config import Settings
from app.services import ocr
from app.services.ocr import (
    OcrError,
    OcrServiceError,
    extract_text,
    parse_fields,
    save_upload,
)


def test_parse_fields_extracts_label_values():
    fields = parse_fields(
        "Wardah UV Shield Aqua Fresh Essence SPF 50 PA++++\n"
        "INGREDIENTS: Aqua, Niacinamide, Glycerin\nNA 18231234567\nEXP: 2027-06\n12M"
    )

    assert fields["brand"] == "wardah"
    assert fields["product_name"] == "UV Shield Aqua Fresh Essence SPF 50 PA++++"
    assert fields["ingredients_text"] == "Aqua, Niacinamide, Glycerin"
    assert fields["bpom_number"] == "NA18231234567"
    assert fields["expiry"] == "2027-06"
    assert fields["pao_months"] == 12


def test_parse_fields_extracts_product_name_from_next_label_line():
    fields = parse_fields(
        "The Originote\nCeratin Moisturizer\n"
        "INGREDIENTS: Aqua, Glycerin\nNA 18231234567"
    )

    assert fields["brand"] == "the originote"
    assert fields["product_name"] == "Ceratin Moisturizer"


def test_parse_fields_does_not_guess_product_name_from_label_metadata():
    fields = parse_fields("Wardah\nINGREDIENTS: Aqua, Niacinamide\nNA 18231234567")

    assert fields["brand"] == "wardah"
    assert fields["product_name"] is None


def _image_bytes(image_format: str = "PNG") -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (16, 16), "white").save(output, format=image_format)
    return output.getvalue()


def test_save_upload_reports_format_and_pixel_limit(tmp_path):
    settings = Settings(ocr_upload_dir=tmp_path, ocr_max_pixels=100)

    with pytest.raises(OcrError, match="Only JPEG, PNG, and WEBP"):
        save_upload(_image_bytes("GIF"), upload_id=uuid.uuid4(), settings=settings)

    with pytest.raises(OcrError, match="Image exceeds OCR_MAX_PIXELS"):
        save_upload(_image_bytes(), upload_id=uuid.uuid4(), settings=settings)


def test_save_upload_compresses_photo_to_jpeg_within_limits(tmp_path):
    source = Image.effect_noise((3000, 2000), 100).convert("RGB")
    raw = io.BytesIO()
    source.save(raw, format="JPEG", quality=90)
    settings = Settings(ocr_upload_dir=tmp_path)

    saved = save_upload(raw.getvalue(), upload_id=uuid.uuid4(), settings=settings)

    assert saved["media_type"] == "image/jpeg"
    assert saved["original_bytes"] == len(raw.getvalue())
    assert saved["stored_bytes"] == saved["path"].stat().st_size
    assert saved["stored_bytes"] <= 1_572_864
    assert saved["stored_bytes"] < saved["original_bytes"]
    assert max(saved["width"], saved["height"]) <= 2048
    with Image.open(saved["path"]) as result:
        assert result.format == "JPEG"
        assert result.size == (saved["width"], saved["height"])


def test_save_upload_honors_stored_byte_cap_and_flattens_alpha_to_white(tmp_path):
    noise = Image.effect_noise((256, 256), 100).convert("RGB")
    raw = io.BytesIO()
    noise.save(raw, format="PNG")
    tight = Settings(
        ocr_upload_dir=tmp_path,
        ocr_max_dimension=256,
        ocr_jpeg_quality=85,
        ocr_max_stored_bytes=16_000,
    )
    saved = save_upload(raw.getvalue(), upload_id=uuid.uuid4(), settings=tight)
    assert max(saved["width"], saved["height"]) <= 256
    assert saved["stored_bytes"] <= 16_000

    transparent = io.BytesIO()
    Image.new("RGBA", (32, 32), (255, 0, 0, 0)).save(transparent, format="PNG")
    flattened = save_upload(
        transparent.getvalue(), upload_id=uuid.uuid4(), settings=Settings(ocr_upload_dir=tmp_path)
    )
    with Image.open(flattened["path"]) as result:
        red, green, blue = result.getpixel((16, 16))
        assert min(red, green, blue) > 240


def test_extract_text_reports_engine_failures_as_service_errors(tmp_path, monkeypatch):
    image_path = tmp_path / "label.png"
    image_path.write_bytes(_image_bytes())
    settings = Settings(ocr_tesseract_cmd="tesseract")

    monkeypatch.setattr(ocr.shutil, "which", lambda _command: None)
    monkeypatch.setattr(ocr.Path, "exists", lambda self: False)
    with pytest.raises(OcrServiceError, match="not available"):
        extract_text(image_path, settings)

    monkeypatch.setattr(ocr.shutil, "which", lambda _command: "tesseract")

    def fail_tesseract(*_args, **_kwargs):
        raise ocr.pytesseract.TesseractError(1, "stderr: /secret/internal/path")

    monkeypatch.setattr(ocr.pytesseract, "image_to_string", fail_tesseract)
    with pytest.raises(OcrServiceError) as err:
        extract_text(image_path, settings)
    assert "secret/internal/path" not in str(err.value)

    def timeout_tesseract(*_args, **_kwargs):
        raise RuntimeError("tesseract timed out")

    monkeypatch.setattr(ocr.pytesseract, "image_to_string", timeout_tesseract)
    with pytest.raises(OcrServiceError, match="timed out"):
        extract_text(image_path, settings)


def test_extract_text_serializes_global_tesseract_command(tmp_path, monkeypatch):
    image_path = tmp_path / "label.png"
    image_path.write_bytes(_image_bytes())
    active = 0
    max_active = 0
    commands: list[str] = []
    lock = threading.Lock()

    def image_to_string(*_args, **_kwargs):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
            commands.append(ocr.pytesseract.pytesseract.tesseract_cmd)
        time.sleep(0.02)
        with lock:
            active -= 1
        return "label"

    monkeypatch.setattr(ocr.shutil, "which", lambda _command: "tesseract")
    monkeypatch.setattr(ocr.pytesseract, "image_to_string", image_to_string)
    settings = [Settings(ocr_tesseract_cmd=command) for command in ("tesseract-a", "tesseract-b")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda item: extract_text(image_path, item), settings)) == ["label", "label"]

    assert max_active == 1
    assert set(commands) == {"tesseract-a", "tesseract-b"}
