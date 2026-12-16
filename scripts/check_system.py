"""PN Studio AI — system check (standard library only, works on Windows and Linux).

Run:  python scripts/check_system.py
Checks: Python, GPU/VRAM/driver, RAM, disk, ffmpeg, git, node, npm, Python 3.11, .env.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OK, WARN, BAD = "OK  ", "WARN", "MISS"


def run(cmd: list[str]) -> str | None:
    """Run a command and return its first output line, or None if it fails."""
    try:
        out = subprocess.run(
            cmd, check=False, capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = (out.stdout or out.stderr).strip()
    return text.splitlines()[0] if text else None


def _fresh_windows_path() -> str:
    """User + machine PATH straight from the registry.

    A terminal opened before an install (e.g. winget) still has the old PATH, so we re-read it.
    """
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


def find_tool(name: str) -> str | None:
    """Find a tool on PATH (also the freshest PATH from the registry on Windows)."""
    return shutil.which(name) or shutil.which(name, path=_fresh_windows_path() or None)


def total_ram_gb() -> float | None:
    if sys.platform == "win32":
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        m = MemStatus()
        m.dwLength = ctypes.sizeof(MemStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))  # type: ignore[attr-defined]
        return m.ullTotalPhys / 1024**3
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1024**2
    return None


def main() -> int:
    rows: list[tuple[str, str, str]] = []

    def add(status: str, item: str, detail: str) -> None:
        rows.append((status, item, detail))

    add(OK, "OS", f"{platform.system()} {platform.release()} ({platform.machine()})")
    add(OK, "Python (this one)", sys.version.split()[0])

    # GPU
    smi = find_tool("nvidia-smi")
    gpu = None
    if smi:
        gpu = run(
            [
                smi,
                "--query-gpu=name,memory.total,memory.free,driver_version",
                "--format=csv,noheader",
            ]
        )
    if gpu:
        add(OK, "GPU", gpu)
        # The nvidia-smi banner line looks like: "| NVIDIA-SMI 610.91  ...  CUDA Version: 13.x |"
        try:
            banner = subprocess.run(
                [smi], check=False, capture_output=True, text=True, timeout=15
            ).stdout
        except (OSError, subprocess.SubprocessError):
            banner = ""
        cuda = next((ln.strip(" |") for ln in banner.splitlines() if "CUDA" in ln), "")
        if cuda:
            add(OK, "Driver/CUDA", " ".join(cuda.split()))
    else:
        add(BAD, "GPU", "no NVIDIA GPU / nvidia-smi found (AI engine will not run)")

    # RAM + disk
    ram = total_ram_gb()
    add(OK if ram and ram >= 16 else WARN, "RAM", f"{ram:.1f} GB" if ram else "unknown")
    free_gb = shutil.disk_usage(ROOT).free / 1024**3
    add(
        OK if free_gb >= 100 else WARN,
        "Disk free",
        f"{free_gb:.0f} GB at {ROOT.anchor} "
        + ("" if free_gb >= 100 else "(100 GB+ recommended for AI models)"),
    )

    # Tools
    tools = {
        "git": (["--version"], "winget install Git.Git"),
        "ffmpeg": (["-version"], "winget install Gyan.FFmpeg"),
        "node": (["--version"], "winget install OpenJS.NodeJS.LTS"),
        "npm": (["--version"], "comes with Node.js"),
    }
    for name, (args, fix) in tools.items():
        path = find_tool(name)
        ver = run([path, *args]) if path else None
        add(OK if ver else BAD, name, ver[:70] if ver else f"not found -> {fix}")

    # Python 3.11 for the backend venv
    py311 = None
    if sys.platform == "win32" and find_tool("py"):
        py311 = run([find_tool("py") or "py", "-3.11", "--version"])
    elif shutil.which("python3.11"):
        py311 = run(["python3.11", "--version"])
    add(
        OK if py311 else BAD,
        "Python 3.11",
        py311 or "not found -> winget install Python.Python.3.11",
    )

    venv = ROOT / ".venv"
    add(
        OK if venv.exists() else WARN,
        "Backend venv",
        str(venv) if venv.exists() else "not created -> run scripts/setup_backend.ps1",
    )

    env = ROOT / ".env"
    if not env.exists():
        add(WARN, ".env", "missing -> Copy-Item .env.example .env")
    else:
        has_db = any(
            ln.startswith("DATABASE_URL=") and ln.strip() != "DATABASE_URL="
            for ln in env.read_text(encoding="utf-8").splitlines()
        )
        add(
            OK if has_db else WARN,
            ".env",
            "DATABASE_URL set (Supabase)"
            if has_db
            else "DATABASE_URL empty -> using local SQLite",
        )

    print("\nPN Studio AI - system check\n" + "-" * 70)
    for status, item, detail in rows:
        print(f"[{status}] {item:<18} {detail}")
    missing = sum(1 for r in rows if r[0] == BAD)
    print("-" * 70)
    print(
        "All required tools found."
        if not missing
        else f"{missing} item(s) missing - see above."
    )
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
