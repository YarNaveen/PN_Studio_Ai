"""Self-made animated overlays (no downloaded assets, so no licence worries).

Each overlay is a short seamless loop of transparent frames drawn with Pillow:
petals (romantic), sparkles (festive/Diwali), confetti (birthday), dust (vintage),
bokeh (soft light circles), diyas (warm rising glows). Encoded once to a PNG .mov
(keeps alpha) and cached in data/temp/overlay_cache/.
"""

from __future__ import annotations

import math
import random
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from pn_studio.core.tools import run_ffmpeg

KINDS = ("petals", "sparkles", "confetti", "dust", "bokeh", "diyas")
LOOP_FRAMES = 48  # 2 s at 24 fps


def _particles(kind: str, w: int, h: int, rng: random.Random) -> list[dict[str, float]]:
    count = {
        "petals": 14,
        "sparkles": 26,
        "confetti": 40,
        "dust": 60,
        "bokeh": 12,
        "diyas": 14,
    }[kind]
    parts = []
    for _ in range(count):
        parts.append(
            {
                "x": rng.uniform(0, w),
                "y": rng.uniform(0, h),
                "size": rng.uniform(0.008, 0.022) * w,
                "loops": rng.choice([1, 1, 2]),  # how many screen-heights per loop
                "sway": rng.uniform(0.01, 0.04) * w,
                "phase": rng.uniform(0, 2 * math.pi),
                "hue": rng.random(),
            }
        )
    return parts


def _draw_frame(kind: str, w: int, h: int, parts: list[dict[str, float]], f: int) -> Image.Image:
    t = f / LOOP_FRAMES  # 0..1 through the loop
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for p in parts:
        s = p["size"]
        wave = math.sin(2 * math.pi * t + p["phase"])
        if kind in ("petals", "confetti", "dust"):  # falling
            y = (p["y"] + p["loops"] * (h + 2 * s) * t) % (h + 2 * s) - s
        elif kind == "diyas":  # rising
            y = (p["y"] - p["loops"] * (h + 2 * s) * t) % (h + 2 * s) - s
        else:  # floating in place
            y = p["y"] + wave * s * 0.6
        x = p["x"] + wave * p["sway"]
        if kind == "petals":
            ang = 2 * math.pi * t * p["loops"] + p["phase"]
            rx, ry = s, s * (0.45 + 0.25 * abs(math.cos(ang)))
            d.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(244, 143, 177, 170))
        elif kind == "confetti":
            colors = [
                (255, 202, 40),
                (66, 165, 245),
                (239, 83, 80),
                (102, 187, 106),
                (171, 71, 188),
            ]
            c = colors[int(p["hue"] * len(colors)) % len(colors)]
            ang = 2 * math.pi * t * 2 + p["phase"]
            cw, ch = s * 0.9, s * 0.5 * abs(math.cos(ang)) + 1
            d.rectangle((x - cw / 2, y - ch / 2, x + cw / 2, y + ch / 2), fill=(*c, 210))
        elif kind == "sparkles":
            a = int(255 * max(0.0, math.sin(2 * math.pi * t * p["loops"] + p["phase"])))
            r = s * 0.9
            gold = (255, 224, 130, a)
            d.line((x - r, y, x + r, y), fill=gold, width=max(1, int(s / 5)))
            d.line((x, y - r, x, y + r), fill=gold, width=max(1, int(s / 5)))
            d.ellipse((x - s / 4, y - s / 4, x + s / 4, y + s / 4), fill=(255, 255, 230, a))
        elif kind == "dust":
            r = max(1.0, s / 6)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 245, 220, 90))
        elif kind == "bokeh":
            r = s * 2.2
            a = int(40 + 30 * (wave + 1))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 236, 200, a))
        elif kind == "diyas":
            r = s * 0.8
            a = int(150 + 80 * math.sin(2 * math.pi * t * 3 + p["phase"]))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 170, 60, max(0, a)))
    if kind in ("bokeh", "diyas", "sparkles"):
        layer = layer.filter(ImageFilter.GaussianBlur(radius=max(1, w / 400)))
    return layer


def overlay_clip(kind: str, size: tuple[int, int], cache_dir: Path, fps: int = 24) -> Path:
    """Return a cached looping overlay .mov (PNG codec, with alpha) for this kind and size."""
    if kind not in KINDS:
        raise ValueError(f"unknown overlay '{kind}'. Choose from: {', '.join(KINDS)}")
    w, h = size
    out = cache_dir / f"{kind}_{w}x{h}_{fps}.mov"
    if out.exists():
        return out
    cache_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(f"{kind}-{w}x{h}")  # same look every time
    parts = _particles(kind, w, h, rng)
    with tempfile.TemporaryDirectory(dir=cache_dir) as tmp:
        for f in range(LOOP_FRAMES):
            _draw_frame(kind, w, h, parts, f).save(Path(tmp) / f"{f:03d}.png")
        tmp_out = out.with_suffix(".tmp.mov")
        run_ffmpeg(
            [
                "-framerate",
                str(fps),
                "-i",
                str(Path(tmp) / "%03d.png"),
                "-c:v",
                "png",
                "-pix_fmt",
                "rgba",
                str(tmp_out),
            ]
        )
        tmp_out.replace(out)
    return out
