"""VideoEngine that runs WanGP locally on our own GPU (free, open-source models).

WanGP lives in engine/Wan2GP with its OWN venv (different PyTorch/CUDA versions than our
backend), so we call it as a subprocess with that venv's python and `wangp_runner.py`.

Speed: loading the models takes ~2.5 minutes, making a 3 s clip only ~40 s. So by default a
"server" subprocess stays alive with the models loaded (`persistent: true`) and is stopped
after `idle_shutdown_s` without work, to give the laptop its RAM back.
"""

from __future__ import annotations

import atexit
import collections
import json
import math
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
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
    persistent: bool = True  # keep models loaded between clips
    idle_shutdown_s: float = 600
    model_dirs: tuple[str, ...] = ()  # where WanGP keeps models; new downloads go to the first

    @property
    def cli_args(self) -> list[str]:
        return ["--attention", self.attention, "--profile", self.profile, *self.extra_cli_args]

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


class WanGPServer:
    """A long-lived wangp_runner.py --serve process. One per config (one GPU, one worker)."""

    def __init__(self, cfg: WanGPConfig, work_dir: Path) -> None:
        self.cfg = cfg
        self.work_dir = work_dir
        self.proc: subprocess.Popen[str] | None = None
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.log_tail: collections.deque[str] = collections.deque(maxlen=400)
        self.lock = threading.Lock()
        self.last_used = time.monotonic()
        self._timer: threading.Timer | None = None

    def _start(self) -> None:
        out_dir = self.work_dir / "wangp_serve"
        out_dir.mkdir(parents=True, exist_ok=True)
        init = out_dir / "init.json"
        init.write_text(
            json.dumps(
                {
                    "output_dir": str(out_dir / "out"),
                    "cli_args": self.cfg.cli_args,
                    "model_dirs": list(self.cfg.model_dirs),
                }
            ),
            encoding="utf-8",
        )
        log.info("starting WanGP server (models load on the first clip)")
        self.proc = subprocess.Popen(
            [str(self.cfg.python), str(RUNNER), "--serve", str(init)],
            cwd=self.cfg.root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.lines = queue.Queue()
        threading.Thread(target=self._read, args=(self.proc, self.lines), daemon=True).start()

    def _read(self, proc: subprocess.Popen[str], q: queue.Queue[str | None]) -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            q.put(line.rstrip("\n"))
        q.put(None)  # process ended

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            if proc.poll() is None and proc.stdin:
                proc.stdin.write("quit\n")
                proc.stdin.flush()
                proc.wait(timeout=20)
        except Exception:
            pass
        if proc.poll() is None:
            proc.kill()
        log.info("WanGP server stopped")

    def _idle_check(self) -> None:
        if time.monotonic() - self.last_used >= self.cfg.idle_shutdown_s and self.lock.acquire(
            blocking=False
        ):
            try:
                self.stop()
            finally:
                self.lock.release()

    def run(self, job_file: Path, timeout_s: float) -> tuple[dict[str, Any], str]:
        """Send one job; returns (PNRESULT dict, recent log text)."""
        with self.lock:
            if self._timer:
                self._timer.cancel()
            if not self.alive():
                self._start()
            assert self.proc is not None and self.proc.stdin is not None
            self.proc.stdin.write(str(job_file) + "\n")
            self.proc.stdin.flush()
            deadline = time.monotonic() + timeout_s
            result: dict[str, Any] | None = None
            self.log_tail.clear()  # keep only this clip's log
            while result is None:
                left = deadline - time.monotonic()
                if left <= 0:
                    self.stop()  # stuck: kill it, the next clip starts a fresh one
                    raise TimeoutError
                try:
                    line = self.lines.get(timeout=min(left, 5))
                except queue.Empty:
                    continue
                if line is None:  # crashed (e.g. hard CUDA error)
                    self.proc = None
                    result = {"success": False, "errors": ["WanGP server stopped unexpectedly"]}
                    break
                self.log_tail.append(line)
                if line.startswith("PNRESULT "):
                    try:
                        result = dict(json.loads(line[len("PNRESULT ") :]))
                    except json.JSONDecodeError:
                        result = {"success": False, "errors": ["bad result line"]}
            self.last_used = time.monotonic()
            self._timer = threading.Timer(self.cfg.idle_shutdown_s + 1, self._idle_check)
            self._timer.daemon = True
            self._timer.start()
            return result, "\n".join(self.log_tail)


_SERVERS: dict[tuple[str, ...], WanGPServer] = {}


def get_server(cfg: WanGPConfig, work_dir: Path) -> WanGPServer:
    key = (str(cfg.root), cfg.model_type, *cfg.cli_args)
    if key not in _SERVERS:
        _SERVERS[key] = WanGPServer(cfg, work_dir)
    return _SERVERS[key]


@atexit.register
def stop_all_servers() -> None:
    """Free the GPU (e.g. before another GPU tool such as SadTalker runs)."""
    for server in _SERVERS.values():
        server.stop()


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
        return self.generate(prompt, image, seconds, resolution, seed, out_path)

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
        """image=None -> text-to-video ('T'); else the photo is frame 1 ('S')."""
        if not self.is_available():
            raise EngineError(f"WanGP is not installed at {self.cfg.root}")
        job_dir = self.work_dir / f"wangp_{uuid.uuid4().hex[:8]}"
        job_dir.mkdir(parents=True, exist_ok=True)
        # WanGP frame counts are 4n+1 (e.g. 81, 121).
        frames = max(17, int(round(seconds * self.cfg.fps / 4)) * 4 + 1)
        job: dict[str, Any] = {
            "output_dir": str(job_dir / "out"),
            "cli_args": self.cfg.cli_args,
            "model_dirs": list(self.cfg.model_dirs),
            "settings": {
                "model_type": self.cfg.model_type,
                "prompt": prompt,
                # S = start image (the user's photo is frame 1), T = text only
                "image_prompt_type": "S" if image is not None else "T",
                **({"image_start": str(image.resolve())} if image is not None else {}),
                "resolution": wangp_resolution(resolution, self.aspect),
                "video_length": frames,
                "num_inference_steps": self.cfg.steps,
                "seed": seed,
                "output_filename": "",
                # finishing done by WanGP itself, e.g. {"temporal_upsampling": "rife*2"}
                **(extra or {}),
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
        # Long continuous videos (sliding windows of ~5 s): the normal limit per 5 s of video.
        timeout = self.cfg.timeout_s * max(1, math.ceil(seconds / 5))
        result, output = self._execute(job_file, job_dir, timeout)
        errors = " | ".join(result.get("errors", [])) or output[-800:]
        gpu_s = float(result.get("seconds", 0.0))
        vram = result.get("vram_peak_mb")
        files = [Path(f) for f in result.get("files", []) if str(f).lower().endswith(".mp4")]
        if not result.get("success") or not files:
            self._record(seconds, gpu_s, vram, seed, False, errors[:500])
            if OOM_PATTERN.search(errors) or OOM_PATTERN.search(output[-4000:]):
                if self.cfg.persistent:  # free all GPU memory before the lighter retry
                    get_server(self.cfg, self.work_dir).stop()
                raise OutOfMemoryError("CUDA out of memory")
            raise EngineError(f"WanGP failed: {errors[:300]}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Sliding windows: WanGP saves the video again after every ~5 s window, so the
        # LAST file is the full take; the earlier ones are partial copies.
        final = next((f for f in reversed(files) if f.exists()), files[-1])
        shutil.move(str(final), out_path)
        for partial in files:
            if partial != final:
                partial.unlink(missing_ok=True)
        self._record(seconds, gpu_s, vram, seed, True, None)
        log.info("WanGP done in %.0fs (peak VRAM %s MB)", gpu_s, vram)
        shutil.rmtree(job_dir / "out", ignore_errors=True)
        return out_path

    def _execute(
        self, job_file: Path, job_dir: Path, timeout_s: float | None = None
    ) -> tuple[dict[str, Any], str]:
        """Run one job: via the warm server (default) or a one-off subprocess."""
        timeout_s = timeout_s or self.cfg.timeout_s
        try:
            if self.cfg.persistent:
                result, output = get_server(self.cfg, self.work_dir).run(job_file, timeout_s)
            else:
                proc = subprocess.run(
                    [str(self.cfg.python), str(RUNNER), str(job_file)],
                    cwd=self.cfg.root,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_s,
                    check=False,
                )
                output = proc.stdout + "\n" + proc.stderr
                result = self._parse(proc.stdout)
        except (subprocess.TimeoutExpired, TimeoutError) as exc:
            self._record(0, 0, None, 0, False, "timeout")
            raise EngineError(f"WanGP timed out after {timeout_s:.0f}s") from exc
        (job_dir / "wangp.log").write_text(output, encoding="utf-8")
        return result, output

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
