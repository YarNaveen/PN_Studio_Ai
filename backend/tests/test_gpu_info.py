import subprocess
from types import SimpleNamespace

import pytest

from pn_studio.services import gpu


def test_no_nvidia_smi_returns_none(monkeypatch) -> None:
    monkeypatch.setattr(gpu.shutil, "which", lambda _: None)
    assert gpu.get_gpu_info() is None


def test_parses_nvidia_smi_output(monkeypatch) -> None:
    monkeypatch.setattr(gpu.shutil, "which", lambda _: "nvidia-smi")
    out = "NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144, 5800, 610.91\n"
    monkeypatch.setattr(gpu.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=out))
    info = gpu.get_gpu_info()
    assert info is not None
    assert info.vram_total_mb == 6144
    assert info.vram_free_mb == 5800


def test_nvidia_smi_error_returns_none(monkeypatch) -> None:
    def boom(*a, **k):
        raise subprocess.TimeoutExpired("nvidia-smi", 5)

    monkeypatch.setattr(gpu.shutil, "which", lambda _: "nvidia-smi")
    monkeypatch.setattr(gpu.subprocess, "run", boom)
    assert gpu.get_gpu_info() is None


@pytest.mark.gpu
def test_real_gpu_present() -> None:
    info = gpu.get_gpu_info()
    assert info is not None and info.vram_total_mb > 0
