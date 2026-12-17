"""Find fonts for titles. English and Hindi (Devanagari) supported.

Search order: assets/fonts/ (open-licence fonts we ship, e.g. Noto) → system fonts.
Text is drawn by FFmpeg drawtext, which uses HarfBuzz, so Devanagari conjuncts render correctly.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pn_studio.core.paths import PROJECT_ROOT

ASSET_FONTS = PROJECT_ROOT / "assets" / "fonts"

# (file names to try in assets/fonts, then absolute system paths)
DISPLAY_CANDIDATES = [
    "PlayfairDisplay-Regular.ttf",
    "NotoSerif-Regular.ttf",
    "C:/Windows/Fonts/georgia.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]
DEVANAGARI_CANDIDATES = [
    "NotoSansDevanagari-Regular.ttf",
    "C:/Windows/Fonts/Nirmala.ttc",
    "C:/Windows/Fonts/Nirmala.ttf",
    "C:/Windows/Fonts/mangal.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
]
SANS_CANDIDATES = [
    "NotoSans-Regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _first_existing(candidates: list[str]) -> Path | None:
    for c in candidates:
        p = Path(c)
        if not p.is_absolute():
            p = ASSET_FONTS / c
        if p.exists():
            return p
    return None


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


@lru_cache
def font_for(kind: str) -> Path | None:
    """kind: 'display' (English titles), 'devanagari' (Hindi), 'sans' (small text)."""
    table = {
        "display": DISPLAY_CANDIDATES,
        "devanagari": DEVANAGARI_CANDIDATES,
        "sans": SANS_CANDIDATES,
    }
    found = _first_existing(table[kind])
    if found is None and kind != "sans":
        return font_for("sans")
    return found


def font_for_text(text: str, kind: str = "display") -> Path | None:
    """Pick a font that can draw this text."""
    return font_for("devanagari") if has_devanagari(text) else font_for(kind)
