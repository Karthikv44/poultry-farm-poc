"""Image processing — kept off the event loop via run_in_executor."""
from __future__ import annotations

import io

from PIL import Image, ImageOps


MAX_UPLOAD_BYTES = 12_000_000  # 12 MB
ANALYSIS_LONG_SIDE = 2048
THUMB_LONG_SIDE = 480


def validate_and_open(raw: bytes) -> Image.Image:
    """Validate size and open; raise ValueError on bad input."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Photo is larger than 12 MB")
    try:
        img = Image.open(io.BytesIO(raw))
        img.verify()  # detect truncated/corrupt files
    except Exception as exc:
        raise ValueError("That file is not a readable photo") from exc
    # Re-open after verify() (PIL closes after verify)
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("RGB")
    return img


def to_jpeg(img: Image.Image, long_side: int, quality: int = 85) -> bytes:
    copy = img.copy()
    copy.thumbnail((long_side, long_side), Image.LANCZOS)
    buf = io.BytesIO()
    copy.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def prepare(raw: bytes) -> tuple[bytes, bytes]:
    """Return (analysis_jpeg, thumb_jpeg). Raises ValueError on bad input."""
    img = validate_and_open(raw)
    analysis = to_jpeg(img, ANALYSIS_LONG_SIDE)
    thumb = to_jpeg(img, THUMB_LONG_SIDE)
    return analysis, thumb
