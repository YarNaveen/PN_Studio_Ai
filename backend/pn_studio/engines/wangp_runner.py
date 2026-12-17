"""Runs INSIDE WanGP's own Python environment (engine/Wan2GP/venv) — not in our backend env.

Usage (called by local_wangp.py, cwd = engine/Wan2GP):
    venv/Scripts/python.exe <this file> job.json

job.json = {"settings": {...WanGP task settings...}, "output_dir": "...", "cli_args": [...]}
Prints one line at the end:  PNRESULT {"success": bool, "files": [...], "errors": [...],
                                       "seconds": float, "vram_peak_mb": int|null}
Keep this file dependency-free (stdlib + WanGP only).
"""

from __future__ import annotations

import contextlib
import json
import sys
import time
from pathlib import Path


def _trust_system_certificates() -> None:
    """Use the OS certificate store for HTTPS (model downloads from Hugging Face).
    Needed on networks that inspect HTTPS; verification stays fully on."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass


def _stub_blocked_audio_libs() -> None:
    """Windows App Control blocks some unsigned DLLs (e.g. soxr, used by librosa for audio
    resampling). Image-to-video never resamples audio, so if the real module can't load we
    put a placeholder in its place; using it raises a clear error instead of crashing imports."""
    import types

    for name in ("soxr",):
        try:
            __import__(name)
        except ImportError as exc:
            stub = types.ModuleType(name)
            reason = f"{name} unavailable on this machine ({exc})"

            def _blocked(*_a: object, _reason: str = reason, **_k: object) -> None:
                raise RuntimeError(_reason)

            stub.resample = _blocked  # type: ignore[attr-defined]
            stub.__version__ = "0.0.0"  # type: ignore[attr-defined]
            sys.modules[name] = stub


def main() -> int:
    _trust_system_certificates()
    _stub_blocked_audio_libs()
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    root = Path.cwd()
    sys.path.insert(0, str(root))
    start = time.monotonic()
    out: dict[str, object] = {"success": False, "files": [], "errors": [], "vram_peak_mb": None}
    try:
        try:
            import torch

            torch.cuda.reset_peak_memory_stats()
        except Exception:
            torch = None
        from shared.api import init

        session = init(
            root=root,
            output_dir=Path(job["output_dir"]),
            cli_args=list(job.get("cli_args", [])),
            console_output=True,
            console_isatty=False,
        )
        settings = session.get_default_settings(job["settings"]["model_type"])
        settings.update(job["settings"])
        result = session.submit_task(settings).result()
        out["success"] = bool(result.success)
        out["files"] = list(result.generated_files)
        out["errors"] = [str(e) for e in result.errors]
        if torch is not None:
            out["vram_peak_mb"] = int(torch.cuda.max_memory_allocated() / 2**20)
        with contextlib.suppress(Exception):
            session.close()
    except Exception as exc:  # report every failure as JSON so the backend can decide
        out["errors"] = [f"{type(exc).__name__}: {exc}"]
    out["seconds"] = round(time.monotonic() - start, 1)
    print("PNRESULT " + json.dumps(out), flush=True)
    return 0 if out["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
