"""The runner's stand-in for packages Windows App Control blocks (no GPU, no WanGP)."""

from __future__ import annotations

import sys

import pytest

from pn_studio.engines.wangp_runner import _BlockedModule


def test_blocked_package_still_imports_but_refuses_to_run() -> None:
    name = "pn_fake_blocked_audio"
    _BlockedModule.install(name, "blocked for the test")
    try:
        import pn_fake_blocked_audio as ta  # type: ignore[import-not-found]
        import pn_fake_blocked_audio.functional as audio_f  # type: ignore[import-not-found]
        from pn_fake_blocked_audio.functional.functional import (  # type: ignore[import-not-found]
            _hz_to_mel,
        )
        from pn_fake_blocked_audio.transforms import MelScale  # type: ignore[import-not-found]

        class MyMel(MelScale):  # type: ignore[misc]  # subclassing at import time works
            pass

        assert ta.__version__ == "0.0.0"
        with pytest.raises(RuntimeError, match="blocked for the test"):
            audio_f.resample(1)
        with pytest.raises(RuntimeError, match="blocked for the test"):
            _hz_to_mel(1)
        with pytest.raises(RuntimeError, match="blocked for the test"):
            MyMel()
    finally:
        for key in [k for k in sys.modules if k.startswith(name)]:
            del sys.modules[key]
        sys.meta_path[:] = [f for f in sys.meta_path if type(f).__name__ != "_Finder"]
