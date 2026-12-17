"""Occasion recipes (pipeline/recipes/*.yaml): styles for A/B previews, titles, AI prompts."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from pn_studio.engines.styles import STYLES

RECIPES_DIR = Path(__file__).with_name("recipes")
LANGUAGES = ("en", "hi", "both")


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


def _parse(data: dict[str, Any]) -> Recipe:
    styles = tuple(data["styles"])
    for s in styles:
        if s not in STYLES:
            raise ValueError(f"recipe {data['id']}: unknown style '{s}'")
    return Recipe(
        id=data["id"],
        name=dict(data["name"]),
        styles=styles,
        title=dict(data["title"]),
        outro=dict(data["outro"]),
        seconds_per_photo=float(data.get("seconds_per_photo", 3.0)),
        ai_max_clips=int(data.get("ai", {}).get("max_clips", 2)),
        motion_prompt=str(data.get("ai", {}).get("motion_prompt", "")),
        safety_suffix=str(data.get("safety_suffix", "")),
    )


@lru_cache
def all_recipes() -> dict[str, Recipe]:
    recipes = {}
    for f in sorted(RECIPES_DIR.glob("*.yaml")):
        r = _parse(yaml.safe_load(f.read_text(encoding="utf-8")))
        recipes[r.id] = r
    return recipes


def get_recipe(occasion: str) -> Recipe:
    try:
        return all_recipes()[occasion]
    except KeyError as exc:
        raise ValueError(f"unknown occasion '{occasion}'") from exc


def localized(texts: dict[str, str], language: str) -> list[str]:
    """Lines to show for a language: 'en', 'hi' or 'both' (English then Hindi)."""
    if language == "both":
        return [texts["en"], texts["hi"]]
    return [texts.get(language) or texts["en"]]
