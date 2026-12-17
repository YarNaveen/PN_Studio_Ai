"""Engine registry (config → engines) and the command-line tool, without a GPU."""

from __future__ import annotations

from pathlib import Path

from pn_studio import cli
from pn_studio.engines import registry
from pn_studio.engines.cloud_provider import CloudVideoEngine
from pn_studio.engines.local_wangp import LocalWanGPEngine
from pn_studio.engines.mock_engine import MockVideoEngine
from tests.test_api import make_settings


def test_registry_builds_engines_from_config(tmp_path: Path) -> None:
    s = make_settings(tmp_path)
    s.raw["engines"]["video"] = "mock"
    assert isinstance(registry.video_engine(s), MockVideoEngine)
    s.raw["engines"]["video"] = "cloud_provider"
    assert isinstance(registry.video_engine(s), CloudVideoEngine)
    s.raw["engines"]["video"] = "local_wangp"
    eng = registry.video_engine(s, aspect="9:16")
    assert isinstance(eng, LocalWanGPEngine)
    assert "--vram-allocator" in eng.cfg.cli_args  # App Control workaround stays configured
    s.raw["engines"]["tts"] = "none"
    assert registry.tts_engine(s) is None
    presets, order = registry.load_presets()
    assert order and all(name in presets for name in order)


def test_cli_samples_and_mock_preview(tmp_path: Path) -> None:
    photos = tmp_path / "photos"
    assert cli.main(["samples", "--out", str(photos), "--count", "3"]) == 0
    assert len(list(photos.glob("*.jpg"))) == 3
    out = tmp_path / "out"
    code = cli.main(
        [
            "job",
            "--photos",
            str(photos),
            "--occasion",
            "birthday",
            "--engine",
            "mock",
            "--duration",
            "10",
            "--out-dir",
            str(out),
        ]
    )
    assert code == 0
    assert list(out.rglob("*.mp4"))
