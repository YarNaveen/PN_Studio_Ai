"""Occasion recipes (pipeline/recipes/*.yaml): styles for A/B previews, titles, AI prompts."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from pn_studio.engines.styles import STYLES

RECIPES_DIR = Path(__file__).with_name("recipes")
# Single languages we have texts + a voice for. A job's language is one of these, "<code>+en"
# (that language and English, e.g. "te+en"), or "both" (old name for "hi+en").
SINGLE_LANGUAGES = ("en", "hi", "te", "ta", "kn", "ml", "mr", "gu", "bn")
LANGUAGE_NAMES = {
    "en": "English",
    "hi": "हिन्दी",
    "te": "తెలుగు",
    "ta": "தமிழ்",
    "kn": "ಕನ್ನಡ",
    "ml": "മലയാളം",
    "mr": "मराठी",
    "gu": "ગુજરાતી",
    "bn": "বাংলা",
}
LANGUAGES = (
    *SINGLE_LANGUAGES,
    "both",
    *(f"{code}+en" for code in SINGLE_LANGUAGES if code != "en"),
)
TRANSLATIONS_FILE = RECIPES_DIR / "translations.yaml"


def language_parts(language: str) -> list[str]:
    """'te+en' -> ['te', 'en'];  'both' -> ['hi', 'en'];  'te' -> ['te']."""
    if language == "both":
        return ["hi", "en"]
    return language.split("+")


@dataclass(frozen=True)
class Recipe:
    id: str
    name: dict[str, str]
    styles: tuple[str, ...]
    title: dict[str, str]
    outro: dict[str, str]
    seconds_per_photo: float
    ai_max_clips: int
    motion_prompt: str
    safety_suffix: str

    def styles_for_round(self, round_no: int) -> tuple[str, str]:
        """Round 1 → styles[0], styles[1]; round 2 → styles[2], styles[3] (wraps around)."""
        i = (round_no - 1) * 2
        n = len(self.styles)
        return self.styles[i % n], self.styles[(i + 1) % n]


def _parse(data: dict[str, Any], extra: dict[str, list[str]] | None = None) -> Recipe:
    """extra = {language: [name, title, outro]} from translations.yaml."""
    name, title, outro = dict(data["name"]), dict(data["title"]), dict(data["outro"])
    for lang, (n, t, o) in (extra or {}).items():
        name[lang], title[lang], outro[lang] = n, t, o
    styles = tuple(data["styles"])
    for s in styles:
        if s not in STYLES:
            raise ValueError(f"recipe {data['id']}: unknown style '{s}'")
    return Recipe(
        id=data["id"],
        name=name,
        styles=styles,
        title=title,
        outro=outro,
        seconds_per_photo=float(data.get("seconds_per_photo", 3.0)),
        ai_max_clips=int(data.get("ai", {}).get("max_clips", 2)),
        motion_prompt=str(data.get("ai", {}).get("motion_prompt", "")),
        safety_suffix=str(data.get("safety_suffix", "")),
    )


@lru_cache
def all_recipes() -> dict[str, Recipe]:
    recipes = {}
    translations = yaml.safe_load(TRANSLATIONS_FILE.read_text(encoding="utf-8")) or {}
    for f in sorted(RECIPES_DIR.glob("*.yaml")):
        if f == TRANSLATIONS_FILE:
            continue
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        r = _parse(data, translations.get(data["id"]))
        recipes[r.id] = r
    return recipes


def get_recipe(occasion: str) -> Recipe:
    try:
        return all_recipes()[occasion]
    except KeyError as exc:
        raise ValueError(f"unknown occasion '{occasion}'") from exc


def localized(texts: dict[str, str], language: str) -> list[str]:
    """Lines to show: one per language; with English, English comes first ('te+en' -> en, te)."""
    parts = language_parts(language)
    if "en" in parts and len(parts) > 1:
        parts = ["en", *[p for p in parts if p != "en"]]
    return [texts.get(p) or texts["en"] for p in parts]
