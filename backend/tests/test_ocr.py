from __future__ import annotations

import io
import uuid

import pytest
from PIL import Image

from app.config import Settings
from app.services.ocr import OcrError, parse_fields, save_upload


def test_parse_fields_extracts_label_values():
    fields = parse_fields(
        "Wardah\nINGREDIENTS: Aqua, Niacinamide, Glycerin\nNA 18231234567\nEXP: 2027-06\n12M"
    )

    assert fields["brand"] == "wardah"
    assert fields["ingredients_text"] == "Aqua, Niacinamide, Glycerin"
    assert fields["bpom_number"] == "NA18231234567"
    assert fields["expiry"] == "2027-06"
    assert fields["pao_months"] == 12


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
