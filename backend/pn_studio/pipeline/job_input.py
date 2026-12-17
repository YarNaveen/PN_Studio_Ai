"""What a user asked for — the input to the pipeline (independent of the API/DB)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

ProgressFn = Callable[[int, str], None]  # (percent 0-100, friendly message)


def no_progress(_pct: int, _msg: str) -> None:
    return None


@dataclass
class JobInput:
    photos: list[Path]
    occasion: str
    title_text: str = ""  # overrides the recipe title if given
    names: str = ""
    date_text: str = ""
    language: str = "en"  # en | hi | both
    duration_s: int = 15  # 15 / 30 / 60 / 90
    aspect: str = "9:16"
    seed: int | None = None
    motion_hint: str = ""
    voiceover: bool = False  # spoken greeting (Piper TTS) under the music
    job_id: str = "local"
    extra: dict[str, str] = field(default_factory=dict)
