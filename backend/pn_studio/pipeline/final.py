"""FINAL: the full video in the chosen style.

1. Pick which photos get AI motion (max N per video, photos with a face first-checked).
2. For each: AI clip (photo = first frame) → face check → retry → or Ken Burns fallback.
3. Optional voice-over (Piper TTS), music ducked under it.
4. Assemble everything at 720p with music, title, outro "Made with PN Studio AI".
5. Optional greeting card (poster PNG) from the first photo.
Every engine call is returned as RunStats so the caller can store ModelRun rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pn_studio.core.logging import get_logger
from pn_studio.engines.ai_clip import make_ai_clip
from pn_studio.engines.base import Segment, TemplateEngine, TTSEngine, VideoEngine
from pn_studio.engines.local_wangp import RunStats
from pn_studio.engines.poster import make_poster
from pn_studio.pipeline.assembler import assemble, title_card
from pn_studio.pipeline.job_input import JobInput, ProgressFn, no_progress
from pn_studio.pipeline.occasions import get_recipe
from pn_studio.pipeline.prompts import motion_prompt
from pn_studio.pipeline.voice import make_voiceover
from pn_studio.safety.face_check import FaceChecker

log = get_logger(__name__)


@dataclass
class FinalResult:
    path: Path
    style: str
    ai_clips: int
    fallbacks: list[str] = field(default_factory=list)
    face_scores: list[float] = field(default_factory=list)
    runs: list[RunStats] = field(default_factory=list)
    voiceover: bool = False
    poster: Path | None = None

    @property
    def gpu_seconds(self) -> float:
        return round(sum(r.gpu_seconds for r in self.runs), 1)


def pick_ai_photos(photos: list[Path], max_clips: int) -> list[int]:
    """Spread AI clips across the video: first photo, then the middle, then the end."""
    if max_clips <= 0 or not photos:
        return []
    n = len(photos)
    candidates = [0, n // 2, n - 1, n // 3, (2 * n) // 3]
    picked: list[int] = []
    for c in candidates:
        if c not in picked:
            picked.append(c)
        if len(picked) == max_clips:
            break
    return sorted(picked)


def make_final(
    template: TemplateEngine,
    video: VideoEngine | None,
    face_checker: FaceChecker | None,
    job: JobInput,
    style: str,
    out_path: Path,
    work_dir: Path,
    presets: dict[str, dict[str, Any]],
    preset_order: list[str],
    *,
    max_ai_clips: int = 2,
    start_preset: str = "dev",
    face_retry_max: int = 2,
    require_face_check: bool = True,
    height: int = 720,
    watermark: str | None = None,
    made_with: str = "Made with PN Studio AI",
    progress: ProgressFn = no_progress,
    tts: TTSEngine | None = None,
    voice_max_chars: int = 220,
    poster_path: Path | None = None,
) -> FinalResult:
    recipe = get_recipe(job.occasion)
    limit = min(max_ai_clips, recipe.ai_max_clips)
    ai_idx = pick_ai_photos(job.photos, limit) if video is not None else []
    result = FinalResult(path=out_path, style=style, ai_clips=0)
    prompt = motion_prompt(recipe, job.motion_hint)

    segments: list[Segment] = [Segment(p) for p in job.photos]
    for k, idx in enumerate(ai_idx):
        assert video is not None
        progress(10 + int(70 * k / max(1, len(ai_idx))), "Adding magic to your memories...")
        outcome = make_ai_clip(
            video,
            face_checker,
            job.photos[idx],
            prompt,
            work_dir / f"ai_{idx:02d}.mp4",
            presets,
            preset_order,
            start_preset=start_preset,
            face_retry_max=face_retry_max,
            require_face_check=require_face_check,
            seed=None if job.seed is None else job.seed + idx,
        )
        result.runs += outcome.runs
        if outcome.path is not None:
            segments[idx] = Segment(outcome.path, kind="clip")
            result.ai_clips += 1
            if outcome.face_score is not None:
                result.face_scores.append(outcome.face_score)
        else:
            result.fallbacks.append(f"photo {idx + 1}: {outcome.fallback_reason}")
            log.info("photo %d uses Ken Burns (%s)", idx + 1, outcome.fallback_reason)

    voice = None
    if job.voiceover:
        progress(82, "Recording the voice-over...")
        voice = make_voiceover(tts, job, recipe, work_dir, voice_max_chars)
        result.voiceover = voice is not None

    progress(85, "Putting your film together...")
    assemble(
        template,
        job,
        recipe,
        style,
        segments,
        out_path,
        duration_s=float(job.duration_s),
        height=height,
        watermark=watermark,
        made_with=made_with,
        metadata={
            "title": f"PN Studio AI – {recipe.name['en']}",
            "pn_ai_generated": "true" if result.ai_clips else "false",
            "pn_style": style,
        },
        voiceover=voice,
    )
    if poster_path is not None:
        progress(96, "Making your greeting card...")
        try:
            result.poster = make_poster(
                job.photos[0],
                title_card(job, recipe).lines,
                poster_path,
                style,
                "4:5",
                watermark,
            )
        except Exception as exc:  # the card is a bonus
            log.warning("poster skipped: %s", exc)
    progress(100, "Your video is ready!")
    return result
