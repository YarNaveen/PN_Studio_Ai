"""Visual styles for template videos: colour grade, transitions, motion, overlay, music mood."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    name: str
    grade: str  # FFmpeg filter chain applied to the whole video ("" = none)
    transitions: tuple[str, ...]  # FFmpeg xfade transition names, used in turn
    transition_s: float
    zoom_amount: float  # how far Ken Burns zooms (0.10 = 10 %)
    overlay: str | None  # default particle overlay
    music_mood: str
    card_color: tuple[int, int, int]  # title/outro card tint
    text_color: str = "white"
    accent_color: str = "#F5C76B"  # warm gold


STYLES: dict[str, Style] = {
    "romantic": Style(
        name="romantic",
        grade=(
            "eq=saturation=1.08:brightness=0.02,"
            "colorbalance=rs=0.06:gs=0.01:bs=-0.05:rm=0.04:bm=-0.03,"
            "vignette=angle=PI/5"
        ),
        transitions=("fade", "dissolve", "smoothleft", "fade"),
        transition_s=0.9,
        zoom_amount=0.10,
        overlay="petals",
        music_mood="romantic",
        card_color=(74, 28, 64),
    ),
    "festive": Style(
        name="festive",
        grade="eq=saturation=1.25:contrast=1.05,colorbalance=rh=0.05:gh=0.03:bh=-0.04",
        transitions=("slideleft", "circleopen", "wipeleft", "radial"),
        transition_s=0.6,
        zoom_amount=0.14,
        overlay="sparkles",
        music_mood="festive",
        card_color=(110, 30, 20),
    ),
    "memories": Style(
        name="memories",
        grade="curves=preset=vintage,eq=saturation=0.85,noise=alls=8:allf=t,vignette=angle=PI/4",
        transitions=("fadeblack", "dissolve", "fade"),
        transition_s=1.1,
        zoom_amount=0.08,
        overlay="dust",
        music_mood="nostalgic",
        card_color=(40, 34, 30),
    ),
    "elegant": Style(
        name="elegant",
        grade="eq=saturation=0.95:contrast=1.04,colorbalance=rs=0.02:bs=0.02",
        transitions=("fade", "smoothup", "fade"),
        transition_s=1.0,
        zoom_amount=0.08,
        overlay="bokeh",
        music_mood="calm",
        card_color=(30, 26, 60),
    ),
    "tribute": Style(
        name="tribute",
        grade="eq=saturation=0.75:brightness=-0.01,vignette=angle=PI/4",
        transitions=("fadeblack", "fade"),
        transition_s=1.4,
        zoom_amount=0.06,
        overlay=None,
        music_mood="calm",
        card_color=(20, 20, 24),
    ),
}


def get_style(name: str) -> Style:
    try:
        return STYLES[name]
    except KeyError as exc:
        raise ValueError(f"unknown style '{name}'. Choose from: {', '.join(STYLES)}") from exc
