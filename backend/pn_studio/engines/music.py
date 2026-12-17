"""Background music.

1. If royalty-free tracks exist in assets/music/<mood>/ (*.mp3, *.m4a, *.wav, *.ogg), use one.
2. Otherwise synthesise a gentle original pad track with FFmpeg (free, no licence issues).
Music is always faded in/out and loudness-normalised later by the template engine.
"""

from __future__ import annotations

import random
from pathlib import Path

from pn_studio.core.paths import PROJECT_ROOT
from pn_studio.core.tools import run_ffmpeg

MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".flac"}

# Chord progressions (frequencies in Hz), 4 chords per mood, one chord per `bar_s` seconds.
MOODS: dict[str, dict[str, object]] = {
    "romantic": {  # Cmaj7 - Am7 - Fmaj7 - G
        "chords": [
            [130.81, 164.81, 196.00, 246.94],
            [110.00, 130.81, 164.81, 196.00],
            [87.31, 130.81, 164.81, 220.00],
            [98.00, 123.47, 146.83, 196.00],
        ],
        "bar_s": 4.0,
        "pulse_hz": 0.0,
    },
    "festive": {  # D - A - Bm - G, with a rhythmic pulse
        "chords": [
            [146.83, 185.00, 220.00, 293.66],
            [110.00, 138.59, 164.81, 220.00],
            [123.47, 146.83, 185.00, 246.94],
            [98.00, 123.47, 146.83, 196.00],
        ],
        "bar_s": 2.0,
        "pulse_hz": 4.0,
    },
    "nostalgic": {  # Am - F - C - E
        "chords": [
            [110.00, 130.81, 164.81, 220.00],
            [87.31, 110.00, 130.81, 174.61],
            [130.81, 164.81, 196.00, 261.63],
            [82.41, 103.83, 123.47, 164.81],
        ],
        "bar_s": 4.0,
        "pulse_hz": 0.0,
    },
    "calm": {  # Fmaj7 - Cmaj7
        "chords": [[87.31, 130.81, 164.81, 220.00], [130.81, 164.81, 196.00, 246.94]],
        "bar_s": 5.0,
        "pulse_hz": 0.0,
    },
}


def find_track(mood: str, seed: int = 0) -> Path | None:
    folder = MUSIC_DIR / mood
    if not folder.is_dir():
        return None
    tracks = sorted(p for p in folder.iterdir() if p.suffix.lower() in AUDIO_EXT)
    return random.Random(seed).choice(tracks) if tracks else None


def _pad_expression(mood: str) -> str:
    cfg = MOODS.get(mood, MOODS["calm"])
    chords: list[list[float]] = cfg["chords"]  # type: ignore[assignment]
    bar = float(cfg["bar_s"])  # type: ignore[arg-type]
    pulse = float(cfg["pulse_hz"])  # type: ignore[arg-type]
    cycle = bar * len(chords)
    terms = []
    for i, chord in enumerate(chords):
        # Soft attack/release inside each bar so chord changes are smooth.
        env = f"min(1,(mod(t,{bar}))/0.8)*min(1,({bar}-mod(t,{bar}))/0.8)"
        gate = f"between(mod(t,{cycle}),{i * bar},{(i + 1) * bar - 0.0001})"
        notes = "+".join(f"sin(2*PI*{f:.2f}*t)+0.3*sin(2*PI*{2 * f:.2f}*t)" for f in chord)
        terms.append(f"{gate}*{env}*({notes})")
    expr = f"0.045*({'+'.join(terms)})"
    if pulse > 0:
        expr = f"{expr}*(0.65+0.35*abs(sin(PI*{pulse}*t)))"
    return expr


def synth_music(mood: str, seconds: float, out_path: Path) -> Path:
    """Render an original ambient track for `mood` (stereo, 44.1 kHz, AAC)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    expr = _pad_expression(mood)
    run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc='{expr}':s=44100:d={seconds + 1:.2f}",
            "-af",
            "lowpass=f=2400,aecho=0.8:0.7:120|240:0.25|0.15,pan=stereo|c0=c0|c1=c0",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            str(out_path),
        ]
    )
    return out_path


def music_for(mood: str, seconds: float, cache_dir: Path, seed: int = 0) -> Path:
    """A real track if available, else a synthesised one (cached by mood + length)."""
    track = find_track(mood, seed)
    if track is not None:
        return track
    out = cache_dir / f"synth_{mood}_{int(seconds + 1)}s.m4a"
    if not out.exists():
        synth_music(mood, seconds, out)
    return out
