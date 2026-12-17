"""Talking photo engines: one photo + one voice file -> a video of that face speaking.

- SadTalkerEngine: free, open source (code Apache-2.0, weights MIT). Runs in its own venv
  (engine/SadTalker/venv, see scripts/setup_sadtalker.py) as a separate process, like WanGP.
  Only the mouth, eyes and head move: the face itself is not changed or swapped.
- MockTalkingEngine: the photo with a slow zoom + the voice. For tests / no GPU.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from pn_studio.core.errors import EngineError, OutOfMemoryError
from pn_studio.core.logging import get_logger
from pn_studio.core.tools import probe_duration, run_ffmpeg

log = get_logger(__name__)


class TalkingEngine(ABC):
    name = "base"

    @abstractmethod
    def speak_photo(self, photo: Path, audio: Path, out_path: Path) -> Path:
        """Make `out_path` (mp4 with sound) where the face in `photo` says `audio`."""

    def is_available(self) -> bool:
        return True


class MockTalkingEngine(TalkingEngine):
    """No AI: the still photo with a gentle zoom, plus the voice."""

    name = "mock"

    def __init__(self) -> None:
        self.calls: list[tuple[Path, Path]] = []

    def speak_photo(self, photo: Path, audio: Path, out_path: Path) -> Path:
        self.calls.append((photo, audio))
        seconds = max(1.0, probe_duration(audio))
        n = int(seconds * 25)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(
            ["-loop", "1", "-framerate", "25", "-i", str(photo), "-i", str(audio),
             "-vf", f"scale=-2:1440,zoompan=z='1+0.04*on/{n}':d=1:s=720x720:fps=25,format=yuv420p",
             "-t", f"{seconds:.2f}", "-c:v", "libx264", "-c:a", "aac", "-shortest", str(out_path)],
            timeout_s=300,
        )  # fmt: skip
        return out_path


@dataclass(frozen=True)
class SadTalkerConfig:
    root: Path  # engine/SadTalker
    size: int = 512  # 256 = faster, 512 = sharper face
    enhancer: str | None = "gfpgan"  # face restorer for crisp detail; None = off
    preprocess: str = "full"  # "full" keeps the whole photo, "crop" = face only
    still: bool = True  # less head movement: looks natural with "full"
    expression_scale: float = 1.0
    timeout_s: float = 1200

    @property
    def python(self) -> Path:
        win = self.root / "venv" / "Scripts" / "python.exe"
        return win if sys.platform == "win32" else self.root / "venv" / "bin" / "python"


class SadTalkerEngine(TalkingEngine):
    name = "sadtalker"

    def __init__(self, cfg: SadTalkerConfig, work_dir: Path) -> None:
        self.cfg = cfg
        self.work_dir = work_dir

    def is_available(self) -> bool:
        ckpt = self.cfg.root / "checkpoints" / f"SadTalker_V0.0.2_{self.cfg.size}.safetensors"
        return self.cfg.python.exists() and ckpt.exists()

    def command(self, photo: Path, audio: Path, result_dir: Path) -> list[str]:
        cfg = self.cfg
        cmd = [
            str(cfg.python), "inference.py",
            "--source_image", str(photo.resolve()),
            "--driven_audio", str(audio.resolve()),
            "--result_dir", str(result_dir.resolve()),
            "--size", str(cfg.size),
            "--preprocess", cfg.preprocess,
            "--expression_scale", str(cfg.expression_scale),
        ]  # fmt: skip
        if cfg.still:
            cmd.append("--still")
        if cfg.enhancer:
            cmd += ["--enhancer", cfg.enhancer]
        return cmd

    def speak_photo(self, photo: Path, audio: Path, out_path: Path) -> Path:
        if not self.is_available():
            raise EngineError("SadTalker is not installed (run scripts/setup_sadtalker.py)")
        result_dir = self.work_dir / f"sadtalker_{int(time.time() * 1000)}"
        result_dir.mkdir(parents=True, exist_ok=True)
        cmd = self.command(photo, audio, result_dir)
        log.info("SadTalker start: size=%s enhancer=%s", self.cfg.size, self.cfg.enhancer)
        started = time.monotonic()
        try:
            proc = subprocess.run(
                cmd, cwd=self.cfg.root, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=self.cfg.timeout_s,
            )  # fmt: skip
        except subprocess.TimeoutExpired as exc:
            raise EngineError("SadTalker took too long") from exc
        output = (proc.stdout or "") + (proc.stderr or "")
        videos = sorted(result_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime)
        if proc.returncode != 0 or not videos:
            tail = output.strip().splitlines()[-15:]
            log.error("SadTalker failed (code %s):\n%s", proc.returncode, "\n".join(tail))
            if "out of memory" in output.lower():
                raise OutOfMemoryError("SadTalker ran out of GPU memory")
            if "No face is detected" in output or "can not detect the landmark" in output:
                raise EngineError("no clear face found in the photo")
            raise EngineError("SadTalker failed: " + (tail[-1] if tail else "no output"))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(videos[-1]), out_path)
        shutil.rmtree(result_dir, ignore_errors=True)
        log.info("SadTalker done in %.0f s", time.monotonic() - started)
        return out_path
