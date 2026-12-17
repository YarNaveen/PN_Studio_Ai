"""Greeting posters / cards: one photo + occasion title, names and date.

Pillow builds the picture (blurred fill, the whole photo, a soft colour band at the bottom);
FFmpeg drawtext writes the words, because it shapes Hindi (Devanagari) correctly and
Pillow on Windows cannot. The photo itself is never changed (no AI here).
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

from pn_studio.core.tools import ff_escape_path, run_ffmpeg
from pn_studio.engines.fonts import font_for, font_for_text
from pn_studio.engines.photo_prep import compose_canvas, load_photo
from pn_studio.engines.styles import get_style

POSTER_SIZES = {
    "9:16": (1080, 1920),
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
    "16:9": (1920, 1080),
}
BAND = 0.36  # bottom part of the poster that holds the words


def _background(photo: Path, size: tuple[int, int], tint: tuple[int, int, int]) -> Image.Image:
    w, h = size
    band_h = int(h * BAND)
    img = compose_canvas(load_photo(photo), (w, h - band_h // 2), margin=0.03)
    canvas = Image.new("RGB", size, tint)
    canvas.paste(img, (0, 0))
    # Soft gradient from the photo into the colour band.
    grad = Image.new("L", (1, band_h))
    for y in range(band_h):
        grad.putpixel((0, y), int(255 * min(1.0, (y / (band_h * 0.55)) ** 1.4)))
    mask = grad.resize((w, band_h))
    band = Image.new("RGB", (w, band_h), tint)
    canvas.paste(band, (0, h - band_h), mask)
    # Thin accent line above the words.
    d = ImageDraw.Draw(canvas)
    y = h - int(band_h * 0.62)
    d.line([(w * 0.42, y), (w * 0.58, y)], fill=(240, 162, 2), width=max(2, w // 360))
    return canvas


def make_poster(
    photo: Path,
    lines: list[str],
    out_path: Path,
    style: str = "festive",
    aspect: str = "4:5",
    watermark: str | None = None,
) -> Path:
    """Write a PNG poster. lines[0] is the big title; the rest are smaller (names, date)."""
    size = POSTER_SIZES.get(aspect, POSTER_SIZES["4:5"])
    st = get_style(style)
    w, h = size
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work = out_path.with_suffix("")
    work.mkdir(parents=True, exist_ok=True)
    bg = work / "bg.png"
    _background(photo, size, st.card_color).save(bg)

    text_lines: list[tuple[str, int, str]] = []
    base = min(w, h)
    for n, raw in enumerate(line.strip() for line in lines if line.strip()):
        fs = int(base * (0.082 if n == 0 else 0.046))
        width_chars = max(8, int(w * 0.86 / (fs * 0.55)))
        for part in textwrap.wrap(raw, width_chars) or [raw]:
            text_lines.append((part, fs, st.text_color if n == 0 else st.accent_color))
    gap = 1.4
    y: float = h - int(h * BAND * 0.6)
    filters: list[str] = []
    for k, (text, fs, color) in enumerate(text_lines):
        txt = work / f"line{k}.txt"
        txt.write_text(text, encoding="utf-8")
        font = font_for_text(text, "display") or font_for("sans")
        filters.append(
            f"drawtext=textfile='{ff_escape_path(txt)}':expansion=none"
            + (f":fontfile='{ff_escape_path(font)}'" if font else "")
            + f":fontsize={fs}:fontcolor={color}:shadowcolor=black@0.4:shadowx=2:shadowy=2"
            f":x=(w-text_w)/2:y={int(y)}"
        )
        y += fs * gap
    if watermark:
        fs = max(14, base // 45)
        filters.append(
            f"drawtext=text='{watermark}':fontsize={fs}:fontcolor=white@0.6"
            + (f":fontfile='{ff_escape_path(f)}'" if (f := font_for("sans")) else "")
            + f":x=w-text_w-{fs}:y=h-text_h-{fs}"
        )
    vf = ",".join(filters) if filters else "null"
    run_ffmpeg(["-i", str(bg), "-vf", vf, "-frames:v", "1", str(out_path)], timeout_s=60)
    for f in work.iterdir():
        f.unlink()
    work.rmdir()
    return out_path
