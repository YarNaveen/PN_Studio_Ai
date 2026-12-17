"""Check and save uploaded photos.

Every photo is decoded with Pillow (so the real format is checked, not the file name),
rotated upright from EXIF, converted to RGB JPEG and saved WITHOUT any metadata — this
strips GPS location and camera data (golden rule: strip EXIF GPS).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from pn_studio.core.errors import ValidationError

FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "MPO": "jpg"}  # MPO = phone JPEGs
MAX_SIDE = 4096  # larger photos are scaled down (videos are at most 1080p anyway)
MIN_SIDE = 256
Image.MAX_IMAGE_PIXELS = 80_000_000  # refuse "decompression bomb" images


@dataclass
class SavedPhoto:
    path: Path
    width: int
    height: int


def check_count(n: int, min_photos: int, max_photos: int) -> None:
    if n < min_photos:
        raise ValidationError(f"Please add at least {min_photos} photos.")
    if n > max_photos:
        raise ValidationError(f"Please choose at most {max_photos} photos.")


def save_photo(
    data: bytes,
    filename: str,
    out_path: Path,
    max_mb: float = 15,
    allowed: tuple[str, ...] = ("jpg", "jpeg", "png", "webp"),
) -> SavedPhoto:
    """Validate one upload and write a clean JPEG to out_path."""
    name = filename or "photo"
    if len(data) > max_mb * 1024 * 1024:
        raise ValidationError(f"'{name}' is bigger than {max_mb:g} MB.")
    if not data:
        raise ValidationError(f"'{name}' is empty.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format or ""
            probe.verify()  # catches truncated / corrupt files
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValidationError(f"'{name}' is not a photo we can read.") from exc
    if FORMATS.get(fmt) not in allowed:
        raise ValidationError(f"'{name}': please use JPG, PNG or WEBP photos.")

    with Image.open(io.BytesIO(data)) as raw:
        im: Image.Image = ImageOps.exif_transpose(raw) or raw  # upright, like on the phone
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
        if min(im.size) < MIN_SIDE:
            raise ValidationError(f"'{name}' is too small (at least {MIN_SIDE} px).")
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # No exif= argument → no metadata at all is written (GPS removed).
        im.save(out_path, "JPEG", quality=92, optimize=True)
        return SavedPhoto(out_path, im.width, im.height)
