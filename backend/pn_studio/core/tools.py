"""Find and run external tools (FFmpeg / ffprobe).

Works on Windows and Linux. On Windows we also look at the freshest PATH from the registry,
because a terminal opened before `winget install` still has the old PATH.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

from pn_studio.core.errors import ToolError
from pn_studio.core.logging import get_logger

log = get_logger(__name__)


def _fresh_windows_path() -> str:
    if sys.platform != "win32":
        return ""
    import winreg

    parts: list[str] = []
    keys = [
        (winreg.HKEY_CURRENT_USER, r"Environment"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
        ),
    ]
    for hive, sub in keys:
        try:
            with winreg.OpenKey(hive, sub) as k:
                parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        except OSError:
            continue
    return os.pathsep.join(parts)


@lru_cache
def find_tool(name: str) -> Path | None:
    """Return the full path of a tool like 'ffmpeg', or None."""
    env_override = os.environ.get(f"PN_{name.upper()}")
    if env_override and Path(env_override).exists():
        return Path(env_override)
    found = shutil.which(name) or shutil.which(name, path=_fresh_windows_path() or None)
    return Path(found) if found else None


def require_tool(name: str) -> Path:
    path = find_tool(name)
    if path is None:
        raise ToolError(
            f"'{name}' was not found. Install it (Windows: winget install Gyan.FFmpeg, "
            f"Linux: apt install ffmpeg) and open a new terminal."
        )
    return path


def run_ffmpeg(args: list[str], timeout_s: float = 900) -> None:
    """Run ffmpeg with the given arguments. Raises ToolError with the last log lines on failure."""
    exe = require_tool("ffmpeg")
    cmd = [str(exe), "-hide_banner", "-loglevel", "error", "-y", *args]
    log.info("ffmpeg start (%d args)", len(args))
    log.debug("ffmpeg cmd: %s", " ".join(cmd))
    start = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ToolError(f"ffmpeg timed out after {timeout_s:.0f}s") from exc
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-15:])
        log.error("ffmpeg failed (code %s): %s", proc.returncode, tail)
        raise ToolError(f"ffmpeg failed: {tail}")
    log.info("ffmpeg done in %.1fs", time.monotonic() - start)


def probe_duration(path: Path) -> float:
    """Duration of a media file in seconds (via ffprobe)."""
    exe = require_tool("ffprobe")
    out = subprocess.run(
        [
            str(exe),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError as exc:
        raise ToolError(f"could not read duration of {path.name}") from exc


def probe_video(path: Path) -> dict[str, str]:
    """Basic stream info: width, height, codec_name, r_frame_rate (first video stream)."""
    exe = require_tool("ffprobe")
    out = subprocess.run(
        [
            str(exe),
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,codec_name,r_frame_rate",
            "-of",
            "default=nw=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    ).stdout
    info: dict[str, str] = {}
    for line in out.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
    return info


def ff_escape_path(path: Path) -> str:
    """Escape a path for an FFmpeg filtergraph option (e.g. fontfile='C\\:/Win/x.ttf')."""
    return path.resolve().as_posix().replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
