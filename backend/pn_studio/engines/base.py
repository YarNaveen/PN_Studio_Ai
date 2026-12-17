"""Engine interfaces. The pipeline only talks to these, never to a concrete engine.

Implementations:
- template_ffmpeg.TemplateFFmpegEngine   (TemplateEngine, no AI)
- local_wangp.LocalWanGPEngine            (VideoEngine, local GPU)
- mock_engine.MockVideoEngine             (VideoEngine, tests — no GPU)
- image_pillow.PillowImageEngine          (ImageEngine, posters)
- tts_local.LocalTTSEngine                (TTSEngine)
- cloud_provider.CloudVideoEngine         (stub, disabled by default)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ASPECTS = ("9:16", "16:9", "1:1")


def frame_size(aspect: str, height: int) -> tuple[int, int]:
    """Output (width, height) for an aspect ratio. `height` = short side (480, 720, ...).

    9:16 at 480 -> 480x854, 16:9 at 480 -> 854x480, 1:1 at 480 -> 480x480. Always even numbers.
    """
    if aspect not in ASPECTS:
        raise ValueError(f"aspect must be one of {ASPECTS}")
    long_side = int(round(height * 16 / 9 / 2)) * 2
    if aspect == "9:16":
        return height, long_side
    if aspect == "16:9":
        return long_side, height
    return height, height


@dataclass
class TextCard:
    """Title or outro card text. Lines can be English or Hindi (Devanagari)."""

    lines: list[str]
    seconds: float = 2.5


@dataclass
class Segment:
    """One piece of the reel: a still photo (gets Ken Burns motion) or a ready-made clip (AI)."""

    path: Path
    kind: str = "photo"  # "photo" | "clip"
    seconds: float | None = None  # None = share the remaining time equally


@dataclass
class ReelSpec:
    """Everything the template engine needs to make one video."""

    segments: list[Segment]
    out_path: Path
    style: str = "romantic"  # see engines/styles.py
    aspect: str = "9:16"
    duration_s: float = 15.0
    height: int = 480  # short side: 480 (preview/dev) or 720 (final)
    fps: int = 24
    title: TextCard | None = None
    outro: TextCard | None = None
    watermark: str | None = None
    music: Path | str | None = "auto"  # file path, "auto" (style mood), or None (silence)
    overlay: str | None = "auto"  # "auto" (style default), a kind name, or None
    voiceover: Path | None = None  # speech audio (WAV/MP3); music is ducked under it
    voice_start_s: float = 0.8
    metadata: dict[str, str] = field(default_factory=dict)


class TemplateEngine(ABC):
    @abstractmethod
    def build_reel(self, spec: ReelSpec) -> Path:
        """Render the reel and return the output path."""


class VideoEngine(ABC):
    name: str = "video"
    model_name: str = ""

    @abstractmethod
    def animate(
        self, image: Path, prompt: str, seconds: float, resolution: int, seed: int, out_path: Path
    ) -> Path:
        """Turn one photo into a short clip (photo = first frame). Returns the clip path."""

    def generate(
        self,
        prompt: str,
        image: Path | None,
        seconds: float,
        resolution: int,
        seed: int,
        out_path: Path,
        extra: dict[str, Any] | None = None,
    ) -> Path:
        """Cinematic mode: text-to-video (image=None) or photo-to-video. Engines that can't
        do text-only raise EngineError."""
        if image is None:
            from pn_studio.core.errors import EngineError

            raise EngineError(f"{self.name} cannot make video from text only")
        return self.animate(image, prompt, seconds, resolution, seed, out_path)

    def is_available(self) -> bool:
        return True


class ImageEngine(ABC):
    @abstractmethod
    def generate(
        self, prompt: str, refs: list[Path], size: tuple[int, int], out_path: Path
    ) -> Path:
        """Make an image (poster / card)."""


class TTSEngine(ABC):
    @abstractmethod
    def speak(self, text: str, language: str, voice: str | None, out_path: Path) -> Path:
        """Turn text into a speech audio file."""
