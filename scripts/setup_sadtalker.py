"""Install SadTalker (talking photo: photo + voice -> speaking face) into engine/SadTalker.

Free and open source: code Apache-2.0 (Tencent), weights MIT. See docs/MODELS.md.
Runs in its OWN venv (engine/SadTalker/venv) so its old libraries can't break WanGP or the app.

    python scripts/setup_sadtalker.py            # clone + venv + weights + fixes (~7 GB)
    python scripts/setup_sadtalker.py --patch    # only re-apply the small code fixes

Works on Windows and Linux. Needs git, Python 3.11 and an NVIDIA GPU (CUDA 12.1 wheels).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "engine" / "SadTalker"
REPO = "https://github.com/OpenTalker/SadTalker.git"
COMMIT = "cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8"  # tested 2026-12-17
# Same build as WanGP: its DLLs pass Windows App Control (2.4.1 cu121 was blocked).
TORCH = ["torch==2.10.0", "torchvision==0.25.0", "torchaudio==2.10.0"]
TORCH_INDEX = "https://download.pytorch.org/whl/cu130"
# Upstream pins (numpy 1.23, scikit-image 0.19, librosa 0.9) have no Python 3.11 wheels.
PACKAGES = [
    "numpy<2",
    "face_alignment==1.4.1",
    "imageio",
    "imageio-ffmpeg",
    "librosa==0.10.2",
    "numba",
    "resampy",
    "pydub",
    "scipy",
    "kornia==0.6.8",
    "tqdm",
    "yacs",
    "pyyaml",
    "joblib",
    "scikit-image",
    "basicsr==1.4.2",
    "facexlib",
    "gfpgan",
    "av",
    "safetensors",
    "truststore",
]
REL = "https://github.com/OpenTalker/SadTalker/releases/download/v0.0.2-rc"
WEIGHTS = {
    "checkpoints/mapping_00109-model.pth.tar": f"{REL}/mapping_00109-model.pth.tar",
    "checkpoints/mapping_00229-model.pth.tar": f"{REL}/mapping_00229-model.pth.tar",
    "checkpoints/SadTalker_V0.0.2_256.safetensors": f"{REL}/SadTalker_V0.0.2_256.safetensors",
    "checkpoints/SadTalker_V0.0.2_512.safetensors": f"{REL}/SadTalker_V0.0.2_512.safetensors",
    "gfpgan/weights/alignment_WFLW_4HG.pth": "https://github.com/xinntao/facexlib/releases/download/v0.1.0/alignment_WFLW_4HG.pth",
    "gfpgan/weights/detection_Resnet50_Final.pth": "https://github.com/xinntao/facexlib/releases/download/v0.1.0/detection_Resnet50_Final.pth",
    "gfpgan/weights/GFPGANv1.4.pth": "https://github.com/TencentARC/GFPGAN/releases/download/v1.3.0/GFPGANv1.4.pth",
    "gfpgan/weights/parsing_parsenet.pth": "https://github.com/xinntao/facexlib/releases/download/v0.2.2/parsing_parsenet.pth",
}


def venv_python() -> Path:
    win = DIR / "venv" / "Scripts" / "python.exe"
    return win if win.exists() else DIR / "venv" / "bin" / "python"


def run(*cmd: str | Path) -> None:
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def patch() -> None:
    """Small fixes so 2023 code runs on today's numpy / torchvision."""
    # 1) numpy >= 1.24 refuses ragged arrays: t[0] is a 1-item array here.
    f = DIR / "src" / "face3d" / "util" / "preprocess.py"
    text = f.read_text(encoding="utf-8")
    old = "trans_params = np.array([w0, h0, s, t[0], t[1]])"
    if old in text:
        f.write_text(
            text.replace(old, "trans_params = np.array([w0, h0, s, float(t[0]), float(t[1])])"),
            encoding="utf-8",
        )
        print("patched", f.name)
    # 2) torchvision >= 0.17 removed functional_tensor, which basicsr 1.4.2 imports.
    out = subprocess.run(
        [
            str(venv_python()),
            "-c",
            "import importlib.util as u;print(u.find_spec('basicsr').origin)",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    deg = Path(out.stdout.strip()).parent / "data" / "degradations.py"
    text = deg.read_text(encoding="utf-8")
    old = "from torchvision.transforms.functional_tensor import rgb_to_grayscale"
    if old in text:
        deg.write_text(
            text.replace(old, "from torchvision.transforms.functional import rgb_to_grayscale"),
            encoding="utf-8",
        )
        print("patched basicsr", deg.name)
    # 4) Windows App Control blocks soxr's DLL (librosa imports it). Our app always sends
    #    16 kHz mono wav, so nothing is resampled: a stand-in module next to inference.py
    #    (first on sys.path) satisfies the import.
    stub = DIR / "soxr.py"
    if not stub.exists():
        stub.write_text(
            '"""Stand-in for soxr (DLL blocked by Windows App Control). PN Studio sends\n'
            '16 kHz audio, so librosa never resamples."""\n\n__version__ = "0.0-stub"\n\n\n'
            "def resample(*args, **kwargs):\n"
            '    raise RuntimeError("resampling disabled: send 16 kHz mono wav")\n',
            encoding="utf-8",
        )
        print("added soxr stand-in")
    # 3) numpy >= 1.24 removed np.float / np.int / np.bool (old aliases of float/int/bool).
    site = deg.parents[2]
    for f in (
        DIR / "src" / "face3d" / "util" / "my_awing_arch.py",
        site / "face_alignment" / "utils.py",
        site / "facexlib" / "alignment" / "awing_arch.py",
    ):
        if f.exists():
            text = f.read_text(encoding="utf-8")
            fixed = re.sub(r"\bnp\.(float|int|bool)\b", r"\1", text)
            if fixed != text:
                f.write_text(fixed, encoding="utf-8")
                print("patched numpy aliases in", f.name)


def install() -> None:
    if not DIR.exists():
        run("git", "clone", REPO, DIR)
        run("git", "-C", DIR, "checkout", COMMIT)
    if not venv_python().exists():
        run(sys.executable, "-m", "venv", DIR / "venv")
    py = venv_python()
    pip = [py, "-m", "pip", "install", "--use-feature=truststore"]  # HTTPS-inspecting networks
    run(*pip, "--upgrade", "pip")
    run(*pip, *TORCH, "--index-url", TORCH_INDEX)
    run(*pip, *PACKAGES)
    for rel, url in WEIGHTS.items():
        target = DIR / rel
        if target.exists() and target.stat().st_size > 0:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", rel)
        urllib.request.urlretrieve(url, target)  # noqa: S310 - fixed GitHub release URLs
    patch()
    print("SadTalker ready:", DIR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--patch", action="store_true", help="only re-apply the code fixes")
    args = parser.parse_args()
    patch() if args.patch else install()
