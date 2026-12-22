"""Engine layer tests: mock engine, retry/OOM/face-drift logic. No GPU needed."""

from pathlib import Path

import pytest

from pn_studio.core.tools import find_tool
from pn_studio.devtools.samples import make_sample_photos
from pn_studio.engines.ai_clip import make_ai_clip
from pn_studio.engines.cloud_provider import CloudVideoEngine
from pn_studio.engines.local_wangp import LocalWanGPEngine, WanGPConfig, wangp_resolution
from pn_studio.engines.mock_engine import MockVideoEngine
from pn_studio.engines.registry import load_presets
from pn_studio.safety.face_check import FaceCheckResult

needs_ffmpeg = pytest.mark.skipif(find_tool("ffmpeg") is None, reason="ffmpeg not installed")
PRESETS, ORDER = load_presets()


class FakeFaceChecker:
    """Returns the given pass/fail sequence, one per check() call."""

    def __init__(self, results: list[bool]) -> None:
        self.available = True
        self.results = results
        self.calls = 0

    def check(self, photo: Path, clip: Path, samples: int = 5) -> FaceCheckResult:
        ok = self.results[min(self.calls, len(self.results) - 1)]
        self.calls += 1
        return FaceCheckResult(ok, 0.8 if ok else 0.1, samples)


@pytest.fixture
def photo(tmp_path: Path) -> Path:
    return make_sample_photos(tmp_path / "in", 1)[0]


def test_wangp_resolution_strings() -> None:
    assert wangp_resolution(480, "9:16") == "480x832"
    assert wangp_resolution(480, "16:9") == "832x480"
    assert wangp_resolution(480, "1:1") == "480x480"


def test_wangp_missing_is_unavailable(tmp_path: Path) -> None:
    eng = LocalWanGPEngine(WanGPConfig(root=tmp_path / "nope"), tmp_path)
    assert not eng.is_available()


def test_wangp_result_parsing() -> None:
    out = 'noise\nPNRESULT {"success": true, "files": ["a.mp4"], "seconds": 12.5}\n'
    assert LocalWanGPEngine._parse(out)["files"] == ["a.mp4"]
    assert LocalWanGPEngine._parse("garbage")["success"] is False


def test_cloud_engine_is_disabled() -> None:
    assert not CloudVideoEngine().is_available()


@needs_ffmpeg
def test_mock_engine_makes_clip(tmp_path: Path, photo: Path) -> None:
    eng = MockVideoEngine()
    out = eng.animate(photo, "smile", 1.0, 240, 1, tmp_path / "clip.mp4")
    assert out.exists() and eng.last_run is not None and eng.last_run.success


@needs_ffmpeg
def test_clip_passes_face_check(tmp_path: Path, photo: Path) -> None:
    res = make_ai_clip(
        MockVideoEngine(), FakeFaceChecker([True]), photo, "p", tmp_path / "c.mp4", PRESETS, ORDER
    )
    assert res.path is not None and res.face_score == 0.8 and res.fallback_reason is None


@needs_ffmpeg
def test_face_drift_retries_then_falls_back(tmp_path: Path, photo: Path) -> None:
    eng = MockVideoEngine()
    fc = FakeFaceChecker([False])
    res = make_ai_clip(eng, fc, photo, "p", tmp_path / "c.mp4", PRESETS, ORDER, face_retry_max=2)
    assert res.path is None and res.fallback_reason == "face drift"
    assert fc.calls == 3  # first try + 2 retries
    assert len({c["seed"] for c in eng.calls}) == 3  # a new seed every retry


@needs_ffmpeg
def test_face_drift_then_success(tmp_path: Path, photo: Path) -> None:
    res = make_ai_clip(
        MockVideoEngine(),
        FakeFaceChecker([False, True]),
        photo,
        "p",
        tmp_path / "c.mp4",
        PRESETS,
        ORDER,
    )
    assert res.path is not None


@needs_ffmpeg
def test_oom_steps_down_preset(tmp_path: Path, photo: Path) -> None:
    eng = MockVideoEngine(oom_times=1)
    res = make_ai_clip(
        eng, FakeFaceChecker([True]), photo, "p", tmp_path / "c.mp4", PRESETS, ORDER, "final"
    )
    assert res.path is not None and res.preset_used == "dev"
    assert len(res.runs) == 2 and not res.runs[0].success


def test_oom_everywhere_falls_back(tmp_path: Path, photo: Path) -> None:
    eng = MockVideoEngine(oom_times=10)
    res = make_ai_clip(eng, FakeFaceChecker([True]), photo, "p", tmp_path / "c.mp4", PRESETS, ORDER)
    assert res.path is None and res.fallback_reason == "out of GPU memory"


def test_no_face_checker_means_no_ai(tmp_path: Path, photo: Path) -> None:
    res = make_ai_clip(MockVideoEngine(), None, photo, "p", tmp_path / "c.mp4", PRESETS, ORDER)
    assert res.path is None and res.fallback_reason == "face check unavailable"


def test_photo_without_clear_face_is_not_animated(tmp_path: Path) -> None:
    from pn_studio.engines.ai_clip import make_ai_clip
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.engines.registry import load_presets

    class NoFaceChecker:
        available = True

        def photo_has_face(self, photo: Path) -> bool:
            return False

    engine = MockVideoEngine()
    presets, order = load_presets()
    out = make_ai_clip(
        engine,
        NoFaceChecker(),  # type: ignore[arg-type]
        tmp_path / "p.jpg",
        "x",
        tmp_path / "c.mp4",
        presets,
        order,
    )
    assert out.path is None and out.fallback_reason == "no clear face to verify"
    assert engine.calls == []  # no GPU time spent


def test_sliding_window_take_keeps_the_last_full_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WanGP saves the video after every window: the last file is the whole take."""
    partial, full = tmp_path / "w1.mp4", tmp_path / "w2.mp4"
    partial.write_bytes(b"5 seconds")
    full.write_bytes(b"10 seconds")
    eng = LocalWanGPEngine(WanGPConfig(root=tmp_path), tmp_path / "work")
    monkeypatch.setattr(eng, "is_available", lambda: True)
    monkeypatch.setattr(
        eng,
        "_execute",
        lambda *_a, **_k: ({"success": True, "files": [str(partial), str(full)]}, ""),
    )
    out = eng.generate("p", None, 10, 720, 7, tmp_path / "take.mp4")
    assert out.read_bytes() == b"10 seconds"
    assert not partial.exists()  # partial copy cleaned up
