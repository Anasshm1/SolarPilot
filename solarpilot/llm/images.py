"""Prepare files before sending them to an LLM: photos are rotated, resized and converted to a
supported format; PDF files are sent as they are."""
import io

from PIL import Image, ImageOps

from solarpilot.config import IMAGE_MAX_SIDE
from solarpilot.errors import UnreadableImageError

_KEEP_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
_EXIF_ORIENTATION = 0x0112


def prepare_image(data: bytes, max_side: int = IMAGE_MAX_SIDE) -> tuple[bytes, str]:
    """Return (image bytes, media type).

    The original bytes are kept when the image is upright, small enough and in a supported
    format. Otherwise the image is rotated using its EXIF data (phone photos), resized so that
    its longest side is at most `max_side`, and saved as JPEG.
    """
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:
        raise UnreadableImageError("The file is not a readable image.") from exc

    needs_rotation = img.getexif().get(_EXIF_ORIENTATION, 1) != 1
    too_big = max(img.size) > max_side
    if img.format in _KEEP_FORMATS and not needs_rotation and not too_big:
        return data, _KEEP_FORMATS[img.format]

    out = ImageOps.exif_transpose(img).convert("RGB")
    out.thumbnail((max_side, max_side), Image.LANCZOS)
    buffer = io.BytesIO()
    out.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue(), "image/jpeg"


PDF_MIME = "application/pdf"


def prepare_attachment(data: bytes) -> tuple[bytes, str]:
    """A PDF is sent as it is (the LLM reads its pages); anything else must be a readable image."""
    if data[:5] == b"%PDF-":
        return data, PDF_MIME
    return prepare_image(data)
