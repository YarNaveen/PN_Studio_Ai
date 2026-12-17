"""Fake VideoEngine for tests and for laptops without the AI engine. Never touches the GPU.

It makes a short clip of the photo with a gentle zoom (FFmpeg), so the rest of the
pipeline can be tested end-to-end. Options let tests simulate failures:
  fail_times=N  → first N calls raise EngineError
  oom_times=N   → first N calls raise OutOfMemoryError
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pn_studio.core.errors import EngineError, OutOfMemoryError
from pn_studio.core.tools import run_ffmpeg
from pn_studio.engines.base import VideoEngine
from pn_studio.engines.local_wangp import RunStats


class MockVideoEngine(VideoEngine):
    name = "mock"
    model_name = "mock-zoom"

    def __init__(self, fail_times: int = 0, oom_times: int = 0) -> None:
        self.fail_times = fail_times
        self.oom_times = oom_times
        self.calls: list[dict[str, object]] = []
        self.last_run: RunStats | None = None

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
        if image is not None:
            return self.animate(image, prompt, seconds, resolution, seed, out_path)
        self.calls.append({"image": None, "prompt": prompt, "seconds": seconds, "seed": seed})
        out_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(
            ["-f", "lavfi", "-i", f"testsrc2=size=832x480:rate=24:duration={seconds}",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_path)],
            timeout_s=120,
        )  # fmt: skip
        self.last_run = RunStats(self.name, self.model_name, seconds, 0.1, None, seed, True)
        return out_path

    def animate(
        self, image: Path, prompt: str, seconds: float, resolution: int, seed: int, out_path: Path
    ) -> Path:
        self.calls.append({"image": image, "seconds": seconds, "seed": seed, "res": resolution})
        if self.oom_times > 0:
            self.oom_times -= 1
            self.last_run = RunStats(self.name, self.model_name, seconds, 0.1, None, seed, False)
            raise OutOfMemoryError("mock CUDA out of memory")
        if self.fail_times > 0:
            self.fail_times -= 1
            self.last_run = RunStats(self.name, self.model_name, seconds, 0.1, None, seed, False)
            raise EngineError("mock failure")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fps = 24
        n = max(1, int(seconds * fps))
        size = resolution if resolution % 2 == 0 else resolution + 1
        run_ffmpeg(
            [
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-t",
                f"{seconds}",
                "-i",
                str(image),
                "-vf",
                f"scale=-2:{size * 2},zoompan=z='1+0.05*on/{n}':d=1:s={size}x{size}:fps={fps},"
                "format=yuv420p",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-t",
                f"{seconds}",
                str(out_path),
            ]
        )
        self.last_run = RunStats(self.name, self.model_name, seconds, 0.5, 0, seed, True)
        return out_path
