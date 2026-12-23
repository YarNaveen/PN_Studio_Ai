"""Cinematic mode: text or photo -> short cinematic shots with camera moves and a film look.

One shot = (prompt, optional photo, camera preset, look preset, aspect, seconds, seed).
  1. The AI engine makes the raw clip (text-to-video, or photo = first frame).
  2. Finishing (FFmpeg, free): upscale, colour grade, vignette, film grain, optional
     2.39:1 letterbox bars.
Several shots are joined with soft cross-fades into one film.

Honest limits (docs/DECISIONS.md #58): on the 6 GB laptop the model is Wan2.2 TI2V 5B at
480p, 3-5 s per shot. Bigger GPUs plug in the same way with bigger models (engine tiers).
"""

from __future__ import annotations

import json
import math
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pn_studio.core.logging import get_logger
from pn_studio.core.tools import probe_duration, run_ffmpeg
from pn_studio.engines.base import VideoEngine

log = get_logger(__name__)


@dataclass(frozen=True)
class Preset:
    label: str
    prompt: str  # words added to the AI prompt
    grade: str = ""  # FFmpeg filters for the film look (looks only)


CAMERAS: dict[str, Preset] = {
    "static": Preset("Still camera", "locked-off static camera"),
    "push_in": Preset("Push in", "slow cinematic dolly push-in toward the subject"),
    "pull_out": Preset("Pull out", "slow dolly pull-back revealing the whole scene"),
    "orbit_left": Preset("Orbit left", "camera slowly orbits around the subject to the left"),
    "orbit_right": Preset("Orbit right", "camera slowly orbits around the subject to the right"),
    "pan_left": Preset("Pan left", "smooth slow pan to the left"),
    "pan_right": Preset("Pan right", "smooth slow pan to the right"),
    "tilt_up": Preset("Tilt up", "slow tilt up"),
    "crane_up": Preset("Crane up", "crane shot rising upward over the scene"),
    "drone": Preset("Drone fly-over", "aerial drone shot gliding forward high above"),
    "handheld": Preset("Handheld", "subtle handheld camera movement, documentary feel"),
    "slow_motion": Preset("Slow motion", "slow motion, gentle graceful movement"),
}

LOOKS: dict[str, Preset] = {
    "natural": Preset(
        "Natural", "natural colours, soft daylight", "eq=contrast=1.04:saturation=1.05"
    ),
    "blockbuster": Preset(
        "Blockbuster",
        "cinematic teal and orange colour grade, dramatic lighting",
        "colorbalance=rs=-0.05:bs=0.07:rh=0.08:bh=-0.07,eq=contrast=1.1:saturation=1.15",
    ),
    "warm_film": Preset(
        "Warm film",
        "warm golden hour light, shot on 35mm film",
        "colorbalance=rm=0.05:bm=-0.05:rh=0.04:bh=-0.04,curves=preset=medium_contrast,"
        "eq=saturation=1.08",
    ),
    "vintage": Preset(
        "Vintage",
        "vintage 1970s film look, faded colours",
        "curves=preset=vintage,eq=saturation=0.85:contrast=0.97",
    ),
    "wedding": Preset(
        "Wedding glow",
        "soft romantic wedding film, warm glowing light, shallow depth of field",
        "colorbalance=rh=0.05:bh=-0.02,curves=preset=lighter,eq=saturation=1.05",
    ),
    "festive": Preset(
        "Festive bright",
        "bright festive colours, sparkling lights, joyful atmosphere",
        "eq=saturation=1.3:contrast=1.06:brightness=0.02",
    ),
    "noir": Preset(
        "Black & white",
        "black and white film, high contrast, moody light",
        "hue=s=0,eq=contrast=1.18",
    ),
}

# Soundtrack mood per look (engines/music.py: real track in assets/music/<mood>/ or generated).
LOOK_MOOD = {
    "natural": "calm",
    "blockbuster": "festive",
    "warm_film": "romantic",
    "vintage": "nostalgic",
    "wedding": "romantic",
    "festive": "festive",
    "noir": "nostalgic",
}

QUALITY_WORDS = "cinematic, highly detailed, sharp focus, smooth natural motion"
FACE_WORDS = "same face and identity as the photo, faces unchanged, no extra people or hands"


@dataclass
class Shot:
    prompt: str
    image: Path | None = None
    camera: str = "push_in"
    look: str = "blockbuster"
    seconds: float = 4.0
    seed: int = 7


@dataclass
class FilmSpec:
    shots: list[Shot]
    aspect: str = "16:9"
    height: int = 720  # finished size (short side); the AI works at 480 on the laptop
    ai_resolution: int = 480
    letterbox: bool = True  # 2.39:1 bars (only for 16:9)
    grain: bool = True
    music: Path | None = None
    fps: int = 24  # 0 = keep the clip's own rate (e.g. 48 fps after RIFE x2)
    engine_extra: dict[str, Any] = field(default_factory=dict)  # e.g. RIFE / AI upscaler
    auto_music: bool = True  # pick a soundtrack from the look when `music` is None
    extra: dict[str, str] = field(default_factory=dict)
    # One continuous take of `length` seconds (no cuts): the AI extends the video window by
    # window (~5 s each); shot i's prompt guides window i. Otherwise: separate shots, joined.
    continuous: bool = False
    length: float = 0.0
    retakes: int = 1  # face changed -> film again with a new seed before the gentle fallback


# Wan2.2 5B sliding windows: 121 frames (~5 s at 24 fps), 5 frames shared between windows.
WINDOW_FRAMES = 121
WINDOW_OVERLAP = 1  # Wan2.2 TI2V 5B continues each window from the last frame (WanGP rule)
WINDOW_SECONDS = (WINDOW_FRAMES - WINDOW_OVERLAP) / 24


def windows_for(seconds: float) -> int:
    """How many ~5 s windows a continuous take of `seconds` needs (= prompt lines to write)."""
    frames = int(round(seconds * 24 / 4)) * 4 + 1
    if frames <= WINDOW_FRAMES:
        return 1
    return 1 + math.ceil((frames - WINDOW_FRAMES) / (WINDOW_FRAMES - WINDOW_OVERLAP))


def build_prompt(shot: Shot) -> str:
    cam = CAMERAS.get(shot.camera, CAMERAS["static"])
    look = LOOKS.get(shot.look, LOOKS["natural"])
    parts = [shot.prompt.strip().rstrip("."), cam.prompt, look.prompt, QUALITY_WORDS]
    if shot.image is not None:
        parts.append(FACE_WORDS)
    return ". ".join(p for p in parts if p) + "."


# Shot words a director uses between cuts. One continuous take has no cuts, so the model
# ignores a jump to "Close-up of ..." and stays on whoever is on screen: we drop them.
CUT_WORDS = re.compile(
    r"^\s*(wide establishing shot|close-up detail shot|close-up of happy faces|close-up|"
    r"detail shot of hands, flowers and decorations|detail shot|medium shot|wide shot|"
    r"slow motion moment|handheld shot moving among the people|handheld shot|"
    r"high wide view from above|reaction shot of family members smiling|reaction shot|"
    r"side angle)\s*(of\b|,)?\s*",
    re.IGNORECASE,
)


def flow_prompt(shot: Shot, index: int) -> str:
    """One line of a continuous take: line 1 opens the scene, later lines say how the SAME
    unbroken shot moves on to the next moment (no cuts, no shot types)."""
    if index == 0:
        return build_prompt(shot)
    subject = CUT_WORDS.sub("", shot.prompt.strip()).strip(" ,.") or shot.prompt.strip()
    moved = Shot(
        prompt=f"In the same unbroken shot, the camera moves on to reveal {subject}",
        image=shot.image,
        camera=shot.camera,
        look=shot.look,
        seconds=shot.seconds,
        seed=shot.seed,
    )
    return build_prompt(moved)


def _size(aspect: str, short: int) -> tuple[int, int]:
    long_side = int(round(short * 16 / 9 / 2)) * 2
    return {"9:16": (short, long_side), "1:1": (short, short)}.get(aspect, (long_side, short))


def finish_filters(spec: FilmSpec, look: str) -> str:
    """FFmpeg filter chain: upscale + grade + vignette + grain + letterbox."""
    w, h = _size(spec.aspect, spec.height)
    chain = [
        f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos",
        f"crop={w}:{h}",
        "unsharp=5:5:0.6",
    ]
    grade = LOOKS.get(look, LOOKS["natural"]).grade
    if grade:
        chain.append(grade)
    chain.append("vignette=PI/5")
    if spec.grain:
        chain.append("noise=alls=7:allf=t")
    if spec.letterbox and spec.aspect == "16:9":
        bar = max(0, int((h - w / 2.39) / 2))
        chain.append(f"drawbox=x=0:y=0:w=iw:h={bar}:color=black:t=fill")
        chain.append(f"drawbox=x=0:y=ih-{bar}:w=iw:h={bar}:color=black:t=fill")
    if spec.fps:
        chain.append(f"fps={spec.fps}")
    chain.append("format=yuv420p")
    return ",".join(chain)


def finish_shot(raw: Path, spec: FilmSpec, look: str, out: Path) -> Path:
    run_ffmpeg(
        [
            "-i", str(raw),
            "-vf", finish_filters(spec, look),
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            str(out),
        ],
        timeout_s=600,
    )  # fmt: skip
    return out


JOIN_GROUP = 8  # shots cross-faded in one FFmpeg run


def join_shots(clips: list[Path], out: Path, music: Path | None, fade: float = 0.6) -> Path:
    """Cross-fade the shots into one film; optional music with fade in/out.

    Long films (up to 36 shots) are joined in groups of JOIN_GROUP first, so FFmpeg never
    decodes dozens of videos at once."""
    if len(clips) == 1 and music is None:
        shutil.copyfile(clips[0], out)
        return out
    if len(clips) > JOIN_GROUP:
        parts = []
        for g in range(0, len(clips), JOIN_GROUP):
            part = out.with_name(f"{out.stem}_part{g // JOIN_GROUP}.mp4")
            parts.append(join_shots(clips[g : g + JOIN_GROUP], part, None, fade))
        join_shots(parts, out, music, fade)
        for part in parts:
            part.unlink(missing_ok=True)
        return out
    args: list[str] = []
    for c in clips:
        args += ["-i", str(c)]
    durations = [probe_duration(c) for c in clips]
    graph, last, offset = [], "[0:v]", 0.0
    for i in range(1, len(clips)):
        offset += durations[i - 1] - fade
        tag = f"[v{i}]"
        graph.append(f"{last}[{i}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}{tag}")
        last = tag
    total = sum(durations) - fade * (len(clips) - 1)
    maps = ["-map", last if graph else "0:v"]
    if music is not None:
        args += ["-stream_loop", "-1", "-i", str(music)]
        graph.append(
            f"[{len(clips)}:a]atrim=0:{total:.3f},afade=t=in:d=1,"
            f"afade=t=out:st={max(0.0, total - 1.5):.3f}:d=1.5,loudnorm=I=-16[aout]"
        )
        maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "160k"]
    if graph:
        args += ["-filter_complex", ";".join(graph)]
    run_ffmpeg(
        [*args, *maps, "-c:v", "libx264", "-crf", "18", "-t", f"{total:.3f}",
         "-movflags", "+faststart", str(out)],
        timeout_s=max(600.0, total * 15),
    )  # fmt: skip
    return out


@dataclass
class FilmResult:
    video: Path
    shots: list[Path]
    prompts: list[str]
    ai_shots: int = 0
    gpu_seconds: float = 0.0
    face_scores: list[float] = field(default_factory=list)
    fallbacks: list[str] = field(default_factory=list)


# (photo, clip) -> (face kept?, similarity or None)
FaceGuard = Callable[[Path, Path], tuple[bool, float | None]]


def make_film(
    engine: VideoEngine,
    spec: FilmSpec,
    work_dir: Path,
    out: Path,
    progress: Callable[[int, int], None] | None = None,
    face_guard: FaceGuard | None = None,
    fallback: VideoEngine | None = None,
) -> FilmResult:
    """Render every shot with the AI engine, finish it, then join them.

    With a photo, `face_guard` checks the face stayed the same; if not, the shot is replaced
    by a gentle photo move from `fallback` (faces stay real - golden rule 6)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    if spec.continuous:
        return _make_continuous(engine, spec, work_dir, out, progress, face_guard, fallback)
    finished: list[Path] = []
    result = FilmResult(out, finished, [])
    for i, shot in enumerate(spec.shots):
        prompt = build_prompt(shot)
        result.prompts.append(prompt)
        if progress is not None:
            progress(i, len(spec.shots))
        # Resume: long films (up to 3 min = 36 shots, hours of GPU time) survive a crash or
        # restart. A shot is reused only if it was finished with exactly the same settings.
        key = json.dumps([prompt, shot.seed, shot.seconds, shot.look, str(shot.image),
                          spec.ai_resolution, spec.height, spec.aspect, spec.letterbox,
                          spec.grain, spec.fps, spec.engine_extra], default=str)  # fmt: skip
        done_file, shot_file = work_dir / f"shot_{i}.done", work_dir / f"shot_{i}.mp4"
        if shot_file.exists() and done_file.exists() and done_file.read_text("utf-8") == key:
            log.info("cinematic shot %d/%d: already filmed, reused", i + 1, len(spec.shots))
            finished.append(shot_file)
            result.ai_shots += 1
            continue
        log.info("cinematic shot %d/%d: %s", i + 1, len(spec.shots), prompt)
        raw = engine.generate(
            prompt=prompt,
            image=shot.image,
            seconds=shot.seconds,
            resolution=spec.ai_resolution,
            seed=shot.seed,
            out_path=work_dir / f"raw_{i}.mp4",
            extra=spec.engine_extra or None,
        )
        run = getattr(engine, "last_run", None)
        result.gpu_seconds += float(getattr(run, "gpu_seconds", 0.0) or 0.0)
        result.ai_shots += 1
        if shot.image is not None and face_guard is not None:
            ok, score = face_guard(shot.image, raw)
            if score is not None:
                result.face_scores.append(score)
            if not ok and fallback is not None:
                result.fallbacks.append(f"shot {i + 1}: face changed -> photo motion")
                result.ai_shots -= 1
                raw = fallback.animate(
                    shot.image, prompt, shot.seconds, spec.ai_resolution, shot.seed,
                    work_dir / f"safe_{i}.mp4",
                )  # fmt: skip
        finished.append(finish_shot(raw, spec, shot.look, shot_file))
        done_file.write_text(key, encoding="utf-8")
        raw.unlink(missing_ok=True)  # keep the disk small on long films
    out.parent.mkdir(parents=True, exist_ok=True)
    join_shots(finished, out, _music(spec, work_dir))
    return result


def _music(spec: FilmSpec, work_dir: Path) -> Path | None:
    if spec.music is not None or not spec.auto_music or not spec.shots:
        return spec.music
    from pn_studio.engines.music import music_for

    total = (spec.length or sum(s.seconds for s in spec.shots)) + 1
    mood = LOOK_MOOD.get(spec.shots[0].look, "calm")
    return music_for(mood, total, work_dir / "music", seed=spec.shots[0].seed)


def _make_continuous(
    engine: VideoEngine,
    spec: FilmSpec,
    work_dir: Path,
    out: Path,
    progress: Callable[[int, int], None] | None,
    face_guard: FaceGuard | None,
    fallback: VideoEngine | None,
) -> FilmResult:
    """One unbroken AI take of spec.length seconds: one prompt line per ~5 s window."""
    first = spec.shots[0]
    seconds = spec.length or sum(s.seconds for s in spec.shots)
    lines = [
        flow_prompt(s, i).replace("\n", " ")
        for i, s in enumerate(spec.shots[: windows_for(seconds)])
    ]
    result = FilmResult(out, [], lines)
    log.info("cinematic take: %.0f s, %d windows", seconds, windows_for(seconds))
    if progress is not None:
        progress(0, 1)
    extra: dict[str, Any] = {
        **spec.engine_extra,
        "multi_prompts_gen_type": "W",  # WanGP: each line guides one sliding window
        "sliding_window_size": WINDOW_FRAMES,
        "sliding_window_overlap": WINDOW_OVERLAP,
    }
    ok = True
    for attempt in range(1 + max(0, spec.retakes)):
        raw = engine.generate(
            prompt="\n".join(lines),
            image=first.image,
            seconds=seconds,
            resolution=spec.ai_resolution,
            seed=first.seed + 1000 * attempt,
            out_path=work_dir / f"take_raw{attempt}.mp4",
            extra=extra,
        )
        run = getattr(engine, "last_run", None)
        result.gpu_seconds += float(getattr(run, "gpu_seconds", 0.0) or 0.0)
        result.ai_shots = 1
        if first.image is None or face_guard is None:
            break
        ok, score = face_guard(first.image, raw)
        if score is not None:
            result.face_scores.append(score)
        if ok:
            break
        log.info("cinematic take: face changed (score %s) -> re-take %d", score, attempt + 1)
    if first.image is not None and not ok and fallback is not None:
        result.fallbacks.append("face changed -> photo motion")
        result.ai_shots = 0
        raw = fallback.animate(first.image, lines[0], seconds, spec.ai_resolution,
                               first.seed, work_dir / "take_safe.mp4")  # fmt: skip
    take = finish_shot(raw, spec, first.look, work_dir / "take.mp4")
    result.shots.append(take)
    out.parent.mkdir(parents=True, exist_ok=True)
    join_shots([take], out, _music(spec, work_dir))
    return result
