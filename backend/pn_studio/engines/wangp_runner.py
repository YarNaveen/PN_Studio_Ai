"""Runs INSIDE WanGP's own Python environment (engine/Wan2GP/venv) — not in our backend env.

Usage (called by local_wangp.py, cwd = engine/Wan2GP):
    venv/Scripts/python.exe <this file> job.json            # one clip, then exit
    venv/Scripts/python.exe <this file> --serve init.json   # keep models loaded (much faster):
        reads one job.json path per line on stdin, answers each with a PNRESULT line;
        the line "quit" (or end of stdin) stops it.

init.json / job.json = {"output_dir": "...", "cli_args": [...], "settings": {...WanGP task...}}
Each job prints:  PNRESULT {"success": bool, "files": [...], "errors": [...],
                            "seconds": float, "vram_peak_mb": int|null}
Keep this file dependency-free (stdlib + WanGP only).
"""

from __future__ import annotations

import contextlib
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any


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


def _init_session(cfg: dict[str, object]) -> object:
    from shared.api import init

    session = init(
        root=Path.cwd(),
        output_dir=Path(str(cfg["output_dir"])),
        cli_args=[str(a) for a in cfg.get("cli_args", [])],  # type: ignore[attr-defined]
        console_output=True,
        console_isatty=False,
    )
    model_dirs = [str(d) for d in cfg.get("model_dirs", []) or []]  # type: ignore[attr-defined]
    if model_dirs:
        # New model downloads go to the FIRST folder (e.g. a second disk); files already
        # in the others (WanGP's ckpts/) are still found.
        from shared.utils import files_locator

        for d in model_dirs[:1]:
            Path(d).mkdir(parents=True, exist_ok=True)
        files_locator.set_checkpoints_paths(model_dirs)
    return session


def _run_task(session: object, job: dict[str, object]) -> dict[str, object]:
    start = time.monotonic()
    out: dict[str, object] = {"success": False, "files": [], "errors": [], "vram_peak_mb": None}
    try:
        torch: Any = None
        with contextlib.suppress(Exception):
            import torch as _torch

            _torch.cuda.reset_peak_memory_stats()
            torch = _torch
        task = dict(job["settings"])  # type: ignore[call-overload]
        settings = session.get_default_settings(task["model_type"])  # type: ignore[attr-defined]
        settings.update(task)
        result = session.submit_task(settings).result()  # type: ignore[attr-defined]
        out["success"] = bool(result.success)
        out["files"] = list(result.generated_files)
        out["errors"] = [str(e) for e in result.errors]
        if torch is not None:
            out["vram_peak_mb"] = int(torch.cuda.max_memory_allocated() / 2**20)
    except Exception as exc:  # report every failure as JSON so the backend can decide
        out["errors"] = [f"{type(exc).__name__}: {exc}"]
    out["seconds"] = round(time.monotonic() - start, 1)
    return out


def _say(out: dict[str, object]) -> None:
    print("PNRESULT " + json.dumps(out), flush=True)


def _load(path: str) -> dict[str, object]:
    return dict(json.loads(Path(path).read_text(encoding="utf-8")))


def main() -> int:
    _trust_system_certificates()
    _stub_blocked_audio_libs()
    sys.path.insert(0, str(Path.cwd()))
    serve = len(sys.argv) > 2 and sys.argv[1] == "--serve"
    try:
        session = _init_session(_load(sys.argv[2] if serve else sys.argv[1]))
    except Exception as exc:
        traceback.print_exc()  # full detail goes to the log via stderr
        _say({"success": False, "files": [], "errors": [f"init: {type(exc).__name__}: {exc}"]})
        return 1
    if not serve:
        out = _run_task(session, _load(sys.argv[1]))
        _say(out)
        with contextlib.suppress(Exception):
            session.close()  # type: ignore[attr-defined]
        return 0 if out["success"] else 1
    print("PNREADY", flush=True)
    for line in sys.stdin:
        path = line.strip()
        if not path:
            continue
        if path == "quit":
            break
        try:
            job = _load(path)
        except Exception as exc:
            _say({"success": False, "files": [], "errors": [f"bad job file: {exc}"]})
            continue
        _say(_run_task(session, job))
    with contextlib.suppress(Exception):
        session.close()  # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
