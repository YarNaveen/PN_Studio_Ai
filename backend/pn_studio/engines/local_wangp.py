"""VideoEngine that runs WanGP locally on our own GPU (free, open-source models).

WanGP lives in engine/Wan2GP with its OWN venv (different PyTorch/CUDA versions than our
backend), so we call it as a subprocess with that venv's python and `wangp_runner.py`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pn_studio.core.errors import EngineError, OutOfMemoryError
from pn_studio.core.logging import get_logger
from pn_studio.engines.base import VideoEngine

log = get_logger(__name__)
RUNNER = Path(__file__).with_name("wangp_runner.py")
OOM_PATTERN = re.compile(r"out of memory|CUDA_ERROR_OUT_OF_MEMORY|OutOfMemoryError", re.I)


@dataclass
class RunStats:
    """What one engine call cost (stored as a ModelRun row by the pipeline)."""

    engine: str
    model_name: str
    seconds_requested: float
    gpu_seconds: float
    vram_peak_mb: int | None
    seed: int
    success: bool
    error: str | None = None


@dataclass
class WanGPConfig:
    root: Path  # engine/Wan2GP
    model_type: str = "ti2v_2_2_fastwan"
    profile: str = "4"  # WanGP memory profile (4 = default, 5 = fail-safe)
    attention: str = "sdpa"
    steps: int = 3
    fps: int = 24
    timeout_s: float = 1800
    extra_cli_args: tuple[str, ...] = ()

    @property
    def python(self) -> Path:
        win = self.root / "venv" / "Scripts" / "python.exe"
        return win if sys.platform == "win32" else self.root / "venv" / "bin" / "python"


def wangp_resolution(resolution: int, aspect: str) -> str:
    """WanGP resolution string, e.g. 480 + 9:16 -> '480x832'. Sides are multiples of 16."""
    long_side = {480: 832, 720: 1280}.get(resolution, int(round(resolution * 16 / 9 / 16)) * 16)
    if aspect == "9:16":
        return f"{resolution}x{long_side}"
    if aspect == "1:1":
        return f"{resolution}x{resolution}"
    return f"{long_side}x{resolution}"


class LocalWanGPEngine(VideoEngine):
    name = "local_wangp"

    def __init__(self, cfg: WanGPConfig, work_dir: Path, aspect: str = "16:9") -> None:
        self.cfg = cfg
        self.work_dir = work_dir
        self.aspect = aspect
        self.model_name = cfg.model_type
        self.last_run: RunStats | None = None

    def is_available(self) -> bool:
        return self.cfg.python.exists() and (self.cfg.root / "wgp.py").exists()

    def animate(
        self, image: Path, prompt: str, seconds: float, resolution: int, seed: int, out_path: Path
    ) -> Path:
        if not self.is_available():
            raise EngineError(f"WanGP is not installed at {self.cfg.root}")
        job_dir = self.work_dir / f"wangp_{uuid.uuid4().hex[:8]}"
        job_dir.mkdir(parents=True, exist_ok=True)
        # WanGP frame counts are 4n+1 (e.g. 81, 121).
        frames = max(17, int(round(seconds * self.cfg.fps / 4)) * 4 + 1)
        job: dict[str, Any] = {
            "output_dir": str(job_dir / "out"),
            "cli_args": [
                "--attention",
                self.cfg.attention,
                "--profile",
                self.cfg.profile,
                *self.cfg.extra_cli_args,
            ],
            "settings": {
                "model_type": self.cfg.model_type,
                "prompt": prompt,
                "image_prompt_type": "S",  # S = start image: the user's photo is frame 1
                "image_start": str(image.resolve()),
                "resolution": wangp_resolution(resolution, self.aspect),
                "video_length": frames,
                "num_inference_steps": self.cfg.steps,
                "seed": seed,
                "output_filename": "",
            },
        }
        job_file = job_dir / "job.json"
        job_file.write_text(json.dumps(job), encoding="utf-8")
        log.info(
            "WanGP start: model=%s res=%s frames=%d steps=%d seed=%d",
            self.cfg.model_type,
            job["settings"]["resolution"],
            frames,
            self.cfg.steps,
            seed,
        )
        try:
            proc = subprocess.run(
                [str(self.cfg.python), str(RUNNER), str(job_file)],
                cwd=self.cfg.root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.cfg.timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            self._record(seconds, 0, None, seed, False, "timeout")
            raise EngineError(f"WanGP timed out after {self.cfg.timeout_s:.0f}s") from exc

        (job_dir / "wangp.log").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        result = self._parse(proc.stdout)
        errors = " | ".join(result.get("errors", [])) or proc.stderr[-800:]
        gpu_s = float(result.get("seconds", 0.0))
        vram = result.get("vram_peak_mb")
        files = [Path(f) for f in result.get("files", []) if str(f).lower().endswith(".mp4")]
        if not result.get("success") or not files:
            self._record(seconds, gpu_s, vram, seed, False, errors[:500])
            if OOM_PATTERN.search(errors) or OOM_PATTERN.search(proc.stderr):
                raise OutOfMemoryError("CUDA out of memory")
            raise EngineError(f"WanGP failed: {errors[:300]}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(files[0]), out_path)
        self._record(seconds, gpu_s, vram, seed, True, None)
        log.info("WanGP done in %.0fs (peak VRAM %s MB)", gpu_s, vram)
        shutil.rmtree(job_dir / "out", ignore_errors=True)
        return out_path

    @staticmethod
    def _parse(stdout: str) -> dict[str, Any]:
        for line in reversed(stdout.splitlines()):
            if line.startswith("PNRESULT "):
                try:
                    return dict(json.loads(line[len("PNRESULT ") :]))
                except json.JSONDecodeError:
                    break
        return {"success": False, "errors": ["no result from WanGP runner"]}

    def _record(
        self, secs: float, gpu_s: float, vram: int | None, seed: int, ok: bool, err: str | None
    ) -> None:
        self.last_run = RunStats(self.name, self.model_name, secs, gpu_s, vram, seed, ok, err)
