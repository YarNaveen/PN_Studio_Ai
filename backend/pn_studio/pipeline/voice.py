"""Voice-over: a short spoken greeting built from the occasion recipe (title + names + outro).

Voice-over is optional and must never break a film: if TTS fails we log it and go on
without a voice.
"""

from __future__ import annotations

from pathlib import Path

from pn_studio.core.logging import get_logger
from pn_studio.core.tools import run_ffmpeg
from pn_studio.engines.base import TTSEngine
from pn_studio.pipeline.job_input import JobInput
from pn_studio.pipeline.occasions import Recipe

log = get_logger(__name__)
FROM = {"en": "With love, from {names}.", "hi": "{names} की ओर से, ढेर सारे प्यार के साथ।"}


def voice_script(job: JobInput, recipe: Recipe, lang: str, max_chars: int = 220) -> str:
    """e.g. 'Happy Diwali. With love, from the Sharma family. May your home glow with joy.'"""
    title = (
        job.title_text.strip() if lang == "en" and job.title_text.strip() else recipe.title[lang]
    )
    stop = "।" if lang == "hi" else "."
    parts = [title.rstrip(".!।") + stop]
    if job.names.strip():
        parts.append(FROM[lang].format(names=job.names.strip()))
    parts.append(recipe.outro[lang].rstrip(".!।") + stop)
    return " ".join(parts)[:max_chars]


def make_voiceover(
    tts: TTSEngine | None, job: JobInput, recipe: Recipe, work_dir: Path, max_chars: int = 220
) -> Path | None:
    if tts is None:
        return None
    langs = ["hi", "en"] if job.language == "both" else [job.language]
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        parts = [
            tts.speak(
                voice_script(job, recipe, lang, max_chars), lang, None, work_dir / f"vo_{lang}.wav"
            )
            for lang in langs
        ]
        if len(parts) == 1:
            return parts[0]
        out = work_dir / "vo_both.wav"
        ins: list[str] = []
        for p in parts:
            ins += ["-i", str(p)]
        # Hindi, a short pause, then English.
        graph = "[0:a]apad=pad_dur=0.6[a0];[a0][1:a]concat=n=2:v=0:a=1[out]"
        run_ffmpeg([*ins, "-filter_complex", graph, "-map", "[out]", str(out)], timeout_s=60)
        return out
    except Exception as exc:  # voice is a bonus, never a reason to fail
        log.warning("voice-over skipped: %s", exc)
        return None
