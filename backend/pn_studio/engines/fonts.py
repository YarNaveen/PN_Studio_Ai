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


# Indian scripts: (unicode range, Noto font name). Windows' Nirmala UI covers all of them.
SCRIPTS: dict[str, tuple[str, str, str]] = {
    "devanagari": ("\u0900", "\u097f", "NotoSansDevanagari-Regular.ttf"),  # Hindi, Marathi
    "bengali": ("\u0980", "\u09ff", "NotoSansBengali-Regular.ttf"),
    "gujarati": ("\u0a80", "\u0aff", "NotoSansGujarati-Regular.ttf"),
    "tamil": ("\u0b80", "\u0bff", "NotoSansTamil-Regular.ttf"),
    "telugu": ("\u0c00", "\u0c7f", "NotoSansTelugu-Regular.ttf"),
    "kannada": ("\u0c80", "\u0cff", "NotoSansKannada-Regular.ttf"),
    "malayalam": ("\u0d00", "\u0d7f", "NotoSansMalayalam-Regular.ttf"),
}


def script_of(text: str) -> str | None:
    """The first Indian script found in the text, or None (Latin)."""
    for ch in text:
        for name, (lo, hi, _font) in SCRIPTS.items():
            if lo <= ch <= hi:
                return name
    return None


def has_devanagari(text: str) -> bool:
    return script_of(text) == "devanagari"


def _script_candidates(script: str) -> list[str]:
    noto = SCRIPTS[script][2]
    if script == "devanagari":
        return DEVANAGARI_CANDIDATES
    return [
        noto,
        "C:/Windows/Fonts/Nirmala.ttc",
        "C:/Windows/Fonts/Nirmala.ttf",
        f"/usr/share/fonts/truetype/noto/{noto}",
        f"/usr/share/fonts/opentype/noto/{noto}",
    ]


@lru_cache
def font_for(kind: str) -> Path | None:
    """kind: 'display' (English titles), 'sans' (small text) or a script name ('telugu', ...)."""
    if kind in SCRIPTS:
        found = _first_existing(_script_candidates(kind))
    else:
        found = _first_existing({"display": DISPLAY_CANDIDATES, "sans": SANS_CANDIDATES}[kind])
    if found is None and kind != "sans":
        return font_for("sans")
    return found


def font_for_text(text: str, kind: str = "display") -> Path | None:
    """Pick a font that can draw this text (Telugu text → a Telugu font, etc.)."""
    script = script_of(text)
    return font_for(script) if script else font_for(kind)
