"""Before / after photos. Every upload is checked, shrunk and re-saved as a fresh JPEG, which also drops
EXIF data such as the phone's GPS position and model."""
from __future__ import annotations

import io
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from . import config

MAX_BYTES = 8 * 1024 * 1024
MAX_SIDE = 1600
DIR = config.DATA_DIR / "photos"
Image.MAX_IMAGE_PIXELS = 40_000_000  # refuse decompression bombs


def save(data: bytes, pid: int, kind: str) -> str:
    if kind not in ("before", "after"):
        raise ValueError("kind")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Photo must be under 8 MB.")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("JPEG", "PNG", "WEBP", "HEIF", "MPO"):
            raise ValueError("Please send a JPG, PNG or WebP photo.")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("That file is not a photo we can read.") from None
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    DIR.mkdir(parents=True, exist_ok=True)
    name = f"{pid}-{kind}-{secrets.token_hex(6)}.jpg"
    img.save(DIR / name, "JPEG", quality=82, optimize=True)  # new file: no EXIF / GPS
    return name


def path_of(name: str | None) -> Path | None:
    if not name or "/" in name or ".." in name:
        return None
    p = DIR / name
    return p if p.is_file() else None
