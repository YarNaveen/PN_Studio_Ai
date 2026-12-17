"""Generate dummy test photos — shapes and colours only, NO real people (safe for a public repo)."""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw

SIZES = [(1200, 1600), (1600, 1067), (1200, 1200), (1080, 1920), (1920, 1080), (1000, 1500)]


def make_sample_photos(out_dir: Path, count: int = 6, seed: int = 7) -> list[Path]:
    """Create `count` JPEGs with gradients, a sun, hills and a simple 'face-like' smiley."""
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for i in range(count):
        w, h = SIZES[i % len(SIZES)]
        top = (rng.randint(40, 120), rng.randint(60, 140), rng.randint(140, 230))
        bottom = (rng.randint(200, 255), rng.randint(120, 200), rng.randint(80, 160))
        img = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(img)
        for y in range(h):
            t = y / (h - 1)
            d.line(
                [(0, y), (w, y)],
                fill=tuple(int(top[c] * (1 - t) + bottom[c] * t) for c in range(3)),
            )
        # sun
        r = min(w, h) // 8
        cx, cy = rng.randint(r, w - r), rng.randint(r, h // 3)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 230, 150))
        # hills
        for k in range(3):
            base = int(h * (0.65 + 0.1 * k))
            color = (40 + 30 * k, 110 + 20 * k, 60 + 10 * k)
            d.ellipse((-w // 3 + k * w // 3, base, w // 2 + k * w // 3, h + h // 2), fill=color)
        # simple smiley "subject" in the middle (lets face-detection tests have a target later)
        fr = min(w, h) // 6
        fx, fy = w // 2, int(h * 0.5)
        d.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=(240, 200, 160), outline=(90, 60, 40))
        e = fr // 6
        for ex in (fx - fr // 3, fx + fr // 3):
            d.ellipse((ex - e, fy - fr // 4 - e, ex + e, fy - fr // 4 + e), fill=(50, 40, 30))
        d.arc(
            (fx - fr // 2, fy - fr // 6, fx + fr // 2, fy + fr // 2),
            20,
            160,
            fill=(120, 40, 40),
            width=max(2, fr // 12),
        )
        d.text((20, 20), f"Sample {i + 1}", fill=(255, 255, 255))
        p = out_dir / f"sample_{i + 1:02d}.jpg"
        img.save(p, "JPEG", quality=90)
        paths.append(p)
    return paths
