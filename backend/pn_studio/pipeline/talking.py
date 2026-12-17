"""Talking photo: one family photo + a message -> the person in the photo says it.

Steps: photo upright (EXIF) -> voice (Piper TTS, any of our 9 languages, or an uploaded
recording) -> talking engine (SadTalker) -> face check -> finish (even size, loudness,
"AI-generated" metadata). If the face check fails, the user gets the still photo with
their voice instead: faces stay real (golden rule 6).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pn_studio.core.errors import EngineError, ValidationError
from pn_studio.core.logging import get_logger
from pn_studio.core.tools import run_ffmpeg
from pn_studio.engines.base import TTSEngine
from pn_studio.engines.photo_prep import load_photo
from pn_studio.engines.talking import MockTalkingEngine, TalkingEngine

log = get_logger(__name__)
MAX_TEXT = 400  # ~25-30 s of speech: plenty for a greeting, keeps GPU time small
MAX_SIDE = 1080
MAX_AUDIO_S = 30  # uploaded recordings are cut to 30 s


@dataclass
class TalkingResult:
    path: Path
    ai: bool  # False when we fell back to the still photo
    face_score: float | None = None
    note: str = ""


def prepare(photo: Path, out: Path) -> Path:
    """Upright, RGB, at most 1080 px on the long side, even sides (video-safe)."""
    img = load_photo(photo)
    scale = min(1.0, MAX_SIDE / max(img.size))
    w, h = (int(img.width * scale) // 2 * 2, int(img.height * scale) // 2 * 2)
    img.resize((w, h)).save(out, quality=95)  # new file: no EXIF / GPS kept
    return out


def finish(raw: Path, out: Path, ai: bool) -> Path:
    run_ffmpeg(
        ["-i", str(raw),
         "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=lanczos,format=yuv420p",
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
         "-metadata", "title=PN Studio AI - talking photo",
         "-metadata", f"pn_ai_generated={'true' if ai else 'false'}",
         "-movflags", "+faststart", str(out)],
        timeout_s=600,
    )  # fmt: skip
    return out


def make_talking_photo(
    engine: TalkingEngine,
    photo: Path,
    out: Path,
    work_dir: Path,
    *,
    text: str | None = None,
    language: str = "en",
    tts: TTSEngine | None = None,
    audio: Path | None = None,
    face_check: Callable[[Path, Path], tuple[bool, float]] | None = None,
    progress: Callable[[int, str], None] = lambda pct, msg: None,
) -> TalkingResult:
    """Make the talking-photo video. Give either `audio` (a recording) or `text` + `tts`."""
    work_dir.mkdir(parents=True, exist_ok=True)
    if audio is None:
        text = (text or "").strip()
        if not text:
            raise ValidationError("Please write what the photo should say.")
        if len(text) > MAX_TEXT:
            raise ValidationError(f"Please keep the message under {MAX_TEXT} characters.")
        if tts is None:
            raise EngineError("voice engine is not available")
        progress(10, "Recording the voice...")
        audio = tts.speak(text, language, None, work_dir / "voice.wav")
    # Any voice (TTS or a recording: mp3, m4a, webm...) -> 16 kHz mono wav, max 30 s:
    # what SadTalker expects, so it never has to resample.
    clean = work_dir / "voice_16k.wav"
    run_ffmpeg(["-y", "-i", str(audio), "-t", str(MAX_AUDIO_S), "-ac", "1", "-ar", "16000",
                str(clean)], timeout_s=120)  # fmt: skip
    audio = clean
    progress(20, "Preparing the photo...")
    still = prepare(photo, work_dir / "photo.jpg")

    progress(30, "Bringing the photo to life...")
    raw = work_dir / "talking_raw.mp4"
    ai, score, note = engine.name != "mock", None, ""  # the mock is not AI
    try:
        engine.speak_photo(still, audio, raw)
        if ai and face_check is not None:
            passed, score = face_check(still, raw)
            if not passed:
                ai, note = False, f"face check failed (score {score:.2f})"
    except EngineError as exc:
        if isinstance(engine, MockTalkingEngine):
            raise
        ai, note = False, f"talking engine failed: {exc}"
    if not ai and note:
        log.warning("talking photo fallback to still photo: %s", note)
        MockTalkingEngine().speak_photo(still, audio, raw)

    progress(90, "Finishing...")
    finish(raw, out, ai)
    progress(100, "Your talking photo is ready!")
    return TalkingResult(out, ai, score, note)
