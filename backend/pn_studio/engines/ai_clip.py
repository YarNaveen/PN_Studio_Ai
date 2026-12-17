"""Make ONE safe AI clip from a photo, with retries, OOM step-down and face-drift fallback.

Order of attempts:
  1. engine.animate(photo, prompt, preset) with seed S
  2. CUDA out of memory → retry with the next lighter preset (final → dev → safe)
  3. face check fails   → retry with a new seed (max `face_retry_max` times)
  4. still failing / engine missing → return None: the pipeline uses Ken Burns (non-AI) instead
Faces are never edited: if in doubt, we fall back to the untouched photo.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pn_studio.core.errors import EngineError, OutOfMemoryError
from pn_studio.core.logging import get_logger
from pn_studio.engines.base import VideoEngine
from pn_studio.engines.local_wangp import RunStats
from pn_studio.safety.face_check import FaceChecker

log = get_logger(__name__)


@dataclass
class ClipOutcome:
    path: Path | None  # None = use Ken Burns fallback
    face_score: float | None = None
    fallback_reason: str | None = None
    runs: list[RunStats] = field(default_factory=list)
    preset_used: str | None = None


def make_ai_clip(
    engine: VideoEngine,
    face_checker: FaceChecker | None,
    photo: Path,
    prompt: str,
    out_path: Path,
    presets: dict[str, dict[str, Any]],
    preset_order: list[str],
    start_preset: str = "dev",
    face_retry_max: int = 2,
    require_face_check: bool = True,
    seed: int | None = None,
) -> ClipOutcome:
    outcome = ClipOutcome(path=None)
    if not engine.is_available():
        outcome.fallback_reason = "AI engine not available"
        return outcome
    if require_face_check and (face_checker is None or not face_checker.available):
        outcome.fallback_reason = "face check unavailable"
        return outcome
    has_face = getattr(face_checker, "photo_has_face", None)
    if require_face_check and has_face is not None and not has_face(photo):
        # Faces we can't find can't be verified, so this photo keeps the safe photo motion.
        outcome.fallback_reason = "no clear face to verify"
        return outcome

    order = (
        preset_order[preset_order.index(start_preset) :]
        if start_preset in preset_order
        else [start_preset]
    )
    rng = random.Random(seed)
    current_seed = seed if seed is not None else rng.randint(1, 2**31 - 1)
    preset_idx = 0
    face_tries = 0
    attempts = 0
    while attempts < len(order) + face_retry_max + 1:
        attempts += 1
        name = order[preset_idx]
        p = presets[name]
        try:
            clip = engine.animate(
                photo,
                prompt,
                float(p.get("seconds", 5)),
                int(str(p.get("resolution", "480p")).rstrip("p")),
                current_seed,
                out_path,
            )
        except OutOfMemoryError:
            _keep_run(engine, outcome)
            if preset_idx + 1 < len(order):
                preset_idx += 1
                log.warning("CUDA OOM → retrying with lighter preset '%s'", order[preset_idx])
                continue
            outcome.fallback_reason = "out of GPU memory"
            return outcome
        except EngineError as exc:
            _keep_run(engine, outcome)
            outcome.fallback_reason = f"engine error: {exc}"
            return outcome
        _keep_run(engine, outcome)
        outcome.preset_used = name
        if face_checker is None or not face_checker.available:
            outcome.path = clip  # only reachable when require_face_check=False
            return outcome
        check = face_checker.check(photo, clip)
        outcome.face_score = check.score
        if check.passed:
            outcome.path = clip
            return outcome
        face_tries += 1
        log.warning("face drift (score %s) on try %d", check.score, face_tries)
        clip.unlink(missing_ok=True)
        if face_tries > face_retry_max:
            outcome.fallback_reason = "face drift"
            return outcome
        current_seed = rng.randint(1, 2**31 - 1)
    outcome.fallback_reason = "too many attempts"
    return outcome


def _keep_run(engine: VideoEngine, outcome: ClipOutcome) -> None:
    run = getattr(engine, "last_run", None)
    if run is not None:
        outcome.runs.append(run)
