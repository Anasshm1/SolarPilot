"""LLM layer without network: JSON parsing, image preparation, bill schema and prompt."""
import io

import pytest
from PIL import Image

from solarpilot.ai.bill_reader import BILL_SCHEMA, bill_prompt
from solarpilot.config import DATA_DIR
from solarpilot.errors import LLMError, UnreadableImageError
from solarpilot.llm import providers
from solarpilot.llm.client import parse_json
from solarpilot.llm.images import prepare_image
from solarpilot.models import BillData


def test_parse_json_accepts_code_fences():
    assert parse_json('```json\n{"months": 2}\n```') == {"months": 2}


def test_parse_json_rejects_text_without_json():
    with pytest.raises(ValueError):
        parse_json("Sorry, I cannot read this bill.")


def _jpeg(size, orientation=None) -> bytes:
    buffer = io.BytesIO()
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    Image.new("RGB", size, "white").save(buffer, format="JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def test_small_upright_image_is_sent_unchanged():
    data = _jpeg((800, 600))
    assert prepare_image(data) == (data, "image/jpeg")


def test_large_image_is_resized():
    data, mime = prepare_image(_jpeg((4000, 3000)))
    assert mime == "image/jpeg"
    assert max(Image.open(io.BytesIO(data)).size) == 1600


def test_phone_photo_is_rotated_with_exif():
    data, _ = prepare_image(_jpeg((400, 200), orientation=6))   # 6 = rotate 90 degrees
    assert Image.open(io.BytesIO(data)).size == (200, 400)


def test_not_an_image_is_rejected():
    with pytest.raises(UnreadableImageError):
        prepare_image(b"not an image")


def test_all_sample_photos_can_be_prepared():
    photos = [p for p in (DATA_DIR / "samples").rglob("*") if p.suffix.lower() in {".jpg", ".webp", ".png"}]
    if not photos:
        pytest.skip("sample bills are private and not in the repository")
    for photo in photos:
        _, mime = prepare_image(photo.read_bytes())
        assert mime in {"image/jpeg", "image/png", "image/webp"}


def test_prompt_names_every_schema_key():
    prompt = bill_prompt()
    for key in BILL_SCHEMA["required"]:
        assert key in prompt


def test_bill_data_from_json_flags_uncertain_fields():
    bill = BillData.from_json({"is_steg_bill": True, "complete": True, "electricity_kwh": 400,
                               "months": 2, "uncertain_fields": ["months"]})
    assert bill.electricity_kwh.value == 400 and not bill.electricity_kwh.uncertain
    assert bill.months.uncertain


def test_unknown_provider_is_rejected():
    with pytest.raises(LLMError):
        providers.call("unknown", "model", "prompt", [])


def test_credentials_are_read_from_environment(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    assert not providers.has_credentials("mistral")
    monkeypatch.setenv("MISTRAL_API_KEY", "test")
    assert providers.has_credentials("mistral")


def test_temporary_errors_are_retried(monkeypatch):
    monkeypatch.setattr(providers, "RETRY_WAITS", (0, 0, 0))
    calls = []

    class Overloaded(Exception):
        code = 503

    def send():
        calls.append(1)
        if len(calls) < 3:
            raise Overloaded()
        return "ok"

    assert providers._with_retries(send, lambda exc: exc.code) == "ok"
    assert len(calls) == 3


def test_permanent_errors_are_not_retried(monkeypatch):
    monkeypatch.setattr(providers, "RETRY_WAITS", (0, 0, 0))

    class BadKey(Exception):
        code = 401

    def send():
        raise BadKey()

    with pytest.raises(BadKey):
        providers._with_retries(send, lambda exc: exc.code)
