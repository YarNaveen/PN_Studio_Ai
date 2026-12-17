"""Prepare photos for video: fix rotation, fit any shape onto the video frame.

Mixed portrait/landscape photos are placed on a blurred copy of themselves ("blurred
background fit"), so nothing is cropped and faces are never cut off or changed.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def load_photo(path: Path) -> Image.Image:
    """Open a photo, rotate it upright using EXIF, convert to RGB."""
    with Image.open(path) as src:
        upright = ImageOps.exif_transpose(src)
        return upright.convert("RGB")


def compose_canvas(
    photo: Image.Image,
    size: tuple[int, int],
    margin: float = 0.04,
    blur_radius: float | None = None,
    darken: float = 0.72,
) -> Image.Image:
    """Return a `size` image: blurred, darkened background + the whole photo centred on top."""
    w, h = size
    # Background: cover-fit (fills the frame), then blur + darken.
    bg = ImageOps.fit(photo, size, method=Image.Resampling.LANCZOS)
    radius = blur_radius if blur_radius is not None else max(w, h) / 30
    bg = bg.filter(ImageFilter.GaussianBlur(radius))
    bg = ImageEnhance.Brightness(bg).enhance(darken)

    # Foreground: contain-fit (whole photo visible) with a small margin.
    max_w, max_h = int(w * (1 - 2 * margin)), int(h * (1 - 2 * margin))
    fg = ImageOps.contain(photo, (max_w, max_h), method=Image.Resampling.LANCZOS)
    # If the photo almost fills the frame anyway, just cover-fit it (no thin blurred bars).
    if fg.width >= max_w * 0.97 and fg.height >= max_h * 0.97:
        return ImageOps.fit(photo, size, method=Image.Resampling.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


def prepare_photo(path: Path, size: tuple[int, int], out_path: Path) -> Path:
    """Load + compose + save as high-quality JPEG (used as FFmpeg input)."""
    canvas = compose_canvas(load_photo(path), size)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "JPEG", quality=92)
    return out_path


def card_background(
    size: tuple[int, int], color: tuple[int, int, int], photo: Path | None, out_path: Path
) -> Path:
    """Background for title/outro cards: a strongly blurred photo tinted with the style colour,
    or a soft vertical gradient when there is no photo."""
    w, h = size
    tint = Image.new("RGB", size, color)
    if photo is not None:
        base = ImageOps.fit(load_photo(photo), size, method=Image.Resampling.LANCZOS)
        base = base.filter(ImageFilter.GaussianBlur(max(w, h) / 18))
        img = Image.blend(base, tint, 0.55)
    else:
        img = Image.new("RGB", size)
        top = tuple(min(255, int(c * 1.5)) for c in color)
        for y in range(h):
            t = y / max(1, h - 1)
            row = tuple(int(top[i] * (1 - t) + color[i] * t) for i in range(3))
            img.paste(row, (0, y, w, y + 1))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "JPEG", quality=92)
    return out_path
