"""Image validation + EXIF stripping (Phase 4 — Media).

Privacy requirement: no location/device metadata (EXIF — including GPS
tags) may persist on stored photos. Stripping happens server-side, inside
the Celery ``process_photo`` task, *after* the raw upload lands in storage
(see app/tasks.py) — never before, so a client can't bypass it by omitting
a client-side step.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageOps

from app.config import settings

# Maps allowed upload content-types to the Pillow format name used when
# re-saving, and the file extension used for the storage key.
_CONTENT_TYPE_FORMATS = {
    "image/jpeg": ("JPEG", ".jpg"),
    "image/png": ("PNG", ".png"),
    "image/webp": ("WEBP", ".webp"),
}


class InvalidImageError(ValueError):
    """Raised when uploaded bytes aren't a decodable, allowed-format image,
    or exceed the configured dimension limit."""


@dataclass
class ProcessedImage:
    data: bytes
    width: int
    height: int


def extension_for_content_type(content_type: str) -> str:
    try:
        return _CONTENT_TYPE_FORMATS[content_type][1]
    except KeyError as exc:
        raise InvalidImageError(f"Unsupported content type: {content_type}") from exc


def strip_exif_and_validate(data: bytes, content_type: str) -> ProcessedImage:
    """Decode ``data``, apply any EXIF orientation (so re-saving without
    EXIF doesn't visually rotate the photo), drop all metadata (including
    GPS), downscale if it exceeds the configured max dimension, and
    re-encode. Raises ``InvalidImageError`` for undecodable/disallowed
    images."""
    try:
        pil_format, _ = _CONTENT_TYPE_FORMATS[content_type]
    except KeyError as exc:
        raise InvalidImageError(f"Unsupported content type: {content_type}") from exc

    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:  # noqa: BLE001 - surface as InvalidImageError
        raise InvalidImageError(f"Could not decode image: {exc}") from exc

    # Bake in EXIF orientation before the EXIF block itself is discarded,
    # so the stripped photo still displays right-side-up.
    image = ImageOps.exif_transpose(image)

    max_dim = settings.max_photo_dimension_px
    if image.width > max_dim or image.height > max_dim:
        image.thumbnail((max_dim, max_dim), Image.LANCZOS)

    if pil_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    # Re-saving through a fresh Image object (no .info/.getexif() passed
    # through) discards all original metadata, EXIF/GPS included.
    clean = Image.new(image.mode, image.size)
    clean.putdata(list(image.getdata()))

    buffer = io.BytesIO()
    clean.save(buffer, format=pil_format)
    return ProcessedImage(data=buffer.getvalue(), width=clean.width, height=clean.height)
