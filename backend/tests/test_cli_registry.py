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
    s.raw["wangp"]["model_dirs"] = ["D:/models", "ckpts"]
    eng = registry.video_engine(s)
    assert isinstance(eng, LocalWanGPEngine)
    assert eng.cfg.model_dirs == ("D:/models", "ckpts")  # kept relative to WanGP, not resolved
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


def test_settings_override_and_backend_check(tmp_path: Path) -> None:
    import pytest

    from pn_studio.core.config import Secrets, check_backends, deep_merge, load_settings

    assert deep_merge({"a": {"x": 1, "y": 2}}, {"a": {"y": 3}}) == {"a": {"x": 1, "y": 3}}
    s = load_settings(
        secrets=Secrets(database_url="", pn_settings_override="config/settings.docker.yaml")
    )
    assert s.raw["auth"]["require_login"] is True and s.raw["credits"]["mock_purchases"] is False
    assert s.raw["credits"]["final_ai_cost"] == 10  # untouched values stay
    check_backends(s)
    s.raw["storage"]["backend"] = "r2"
    with pytest.raises(ValueError, match="not available yet"):
        check_backends(s)


def test_indian_languages_have_texts_voices_and_fonts() -> None:
    from pn_studio.core.config import load_settings
    from pn_studio.engines.fonts import script_of
    from pn_studio.pipeline.occasions import (
        LANGUAGES,
        SINGLE_LANGUAGES,
        all_recipes,
        language_parts,
        localized,
    )

    voices = load_settings().raw["tts"]["voices"]
    for code in SINGLE_LANGUAGES:
        assert code in voices  # a voice for every language we offer
        assert f"{code}+en" in LANGUAGES or code == "en"
        for r in all_recipes().values():
            assert r.title.get(code) and r.outro.get(code) and r.name.get(code)
    assert script_of(all_recipes()["diwali"].title["te"]) == "telugu"
    assert language_parts("te+en") == ["te", "en"] and language_parts("both") == ["hi", "en"]
    assert localized(all_recipes()["diwali"].title, "te+en")[0] == "Happy Diwali"
