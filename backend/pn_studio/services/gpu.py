"""Read GPU info via `nvidia-smi` (no PyTorch needed). Returns None if there is no NVIDIA GPU."""

import shutil
import subprocess

from pydantic import BaseModel


class GpuInfo(BaseModel):
    name: str
    vram_total_mb: int
    vram_free_mb: int
    driver: str


def get_gpu_info(timeout_s: float = 5.0) -> GpuInfo | None:
    exe = shutil.which("nvidia-smi")
    if exe is None:
        return None
    try:
        out = subprocess.run(
            [
                exe,
                "--query-gpu=name,memory.total,memory.free,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    first = out.strip().splitlines()[0] if out.strip() else ""
    parts = [p.strip() for p in first.split(",")]
    if len(parts) != 4:
        return None
    try:
        return GpuInfo(
            name=parts[0],
            vram_total_mb=int(float(parts[1])),
            vram_free_mb=int(float(parts[2])),
            driver=parts[3],
        )
    except ValueError:
        return None
