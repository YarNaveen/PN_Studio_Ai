"""Pipeline tests: recipes, previews (A/B), final with mock AI. No GPU."""

from pathlib import Path

import pytest

from pn_studio.core.tools import find_tool, probe_video
from pn_studio.devtools.samples import make_sample_photos
from pn_studio.engines.mock_engine import MockVideoEngine
from pn_studio.engines.registry import load_presets
from pn_studio.engines.styles import STYLES
from pn_studio.engines.template_ffmpeg import TemplateFFmpegEngine
from pn_studio.pipeline.assembler import title_card
from pn_studio.pipeline.final import make_final, pick_ai_photos
from pn_studio.pipeline.job_input import JobInput
from pn_studio.pipeline.occasions import all_recipes, get_recipe, localized
from pn_studio.pipeline.preview import make_previews
from pn_studio.pipeline.prompts import motion_prompt
from pn_studio.safety.face_check import FaceCheckResult

needs_ffmpeg = pytest.mark.skipif(find_tool("ffmpeg") is None, reason="ffmpeg not installed")

OCCASIONS = {
    "wedding_anniversary",
    "wedding",
    "birthday",
    "diwali",
    "christmas",
    "eid",
    "raksha_bandhan",
    "babys_first_year",
    "memorial",
    "friendship",
    "general_memories",
}


class PassingFaceChecker:
    available = True

    def check(self, photo: Path, clip: Path, samples: int = 5) -> FaceCheckResult:
        return FaceCheckResult(True, 0.9, samples)


def test_all_occasions_have_valid_recipes() -> None:
    recipes = all_recipes()
    assert set(recipes) == OCCASIONS
    for r in recipes.values():
        assert len(r.styles) >= 2 and all(s in STYLES for s in r.styles)
        assert r.title["en"] and r.title["hi"] and r.outro["hi"]
        assert "faces unchanged" in r.safety_suffix


def test_preview_rounds_use_different_styles() -> None:
    r = get_recipe("wedding_anniversary")
    assert r.styles_for_round(1) == ("romantic", "memories")
    assert r.styles_for_round(2) == ("elegant", "festive")


def test_localized_both_languages() -> None:
    assert localized({"en": "Happy Diwali", "hi": "शुभ दीपावली"}, "both") == [
        "Happy Diwali",
        "शुभ दीपावली",
    ]


def test_title_card_uses_user_title_and_names(tmp_path: Path) -> None:
    job = JobInput(photos=[], occasion="birthday", title_text="Happy 60th!", names="Papa")
    assert title_card(job, get_recipe("birthday")).lines == ["Happy 60th!", "Papa"]


def test_prompt_has_safety_and_filters_bad_hints() -> None:
    r = get_recipe("birthday")
    assert motion_prompt(r).endswith("faces unchanged, natural realistic movement, no distortion")
    assert "nude" not in motion_prompt(r, "make them nude")


def test_pick_ai_photos_spreads_out() -> None:
    photos = [Path(f"{i}.jpg") for i in range(6)]
    assert pick_ai_photos(photos, 2) == [0, 3]
    assert pick_ai_photos(photos, 0) == []
    assert pick_ai_photos(photos[:1], 2) == [0]


@needs_ffmpeg
def test_previews_make_two_options(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 3)
    job = JobInput(photos=photos, occasion="birthday", names="Asha", aspect="1:1")
    eng = TemplateFFmpegEngine(tmp_path / "t", tmp_path / "c")
    seen: list[int] = []
    results = make_previews(eng, job, tmp_path / "out", progress=lambda p, m: seen.append(p))
    assert [r.option for r in results] == ["A", "B"]
    assert all(r.path.exists() for r in results)
    assert seen[-1] == 100


@needs_ffmpeg
def test_final_with_mock_ai(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 3)
    job = JobInput(photos=photos, occasion="diwali", duration_s=8, aspect="16:9", seed=5)
    presets, order = load_presets()
    res = make_final(
        TemplateFFmpegEngine(tmp_path / "t", tmp_path / "c"),
        MockVideoEngine(),
        PassingFaceChecker(),  # type: ignore[arg-type]
        job,
        "festive",
        tmp_path / "final.mp4",
        tmp_path / "work",
        presets,
        order,
        height=240,
    )
    assert res.ai_clips == 2 and not res.fallbacks
    assert res.face_scores == [0.9, 0.9]
    assert probe_video(res.path)["height"] == "240"


@needs_ffmpeg
def test_final_falls_back_when_ai_fails(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 2)
    job = JobInput(photos=photos, occasion="friendship", duration_s=6, aspect="1:1")
    presets, order = load_presets()
    res = make_final(
        TemplateFFmpegEngine(tmp_path / "t", tmp_path / "c"),
        MockVideoEngine(fail_times=5),
        PassingFaceChecker(),  # type: ignore[arg-type]
        job,
        "memories",
        tmp_path / "final.mp4",
        tmp_path / "work",
        presets,
        order,
        height=240,
    )
    assert res.ai_clips == 0 and len(res.fallbacks) == 2
    assert res.path.exists()  # the video is still made (Ken Burns)


# ---------------- Phase 7: voice-over + posters ----------------
class SineTTS:
    """Fake TTS: a 1.5 s tone instead of speech (tests stay offline)."""

    def __init__(self) -> None:
        self.texts: list[tuple[str, str]] = []

    def speak(self, text: str, language: str, voice: str | None, out_path: Path) -> Path:
        from pn_studio.core.tools import run_ffmpeg

        self.texts.append((language, text))
        run_ffmpeg(["-f", "lavfi", "-i", "sine=f=440:d=1.5", str(out_path)], timeout_s=30)
        return out_path


def test_voice_script_uses_recipe_and_names() -> None:
    from pn_studio.pipeline.voice import voice_script

    job = JobInput(photos=[], occasion="diwali", names="the Sharma family")
    r = get_recipe("diwali")
    assert voice_script(job, r, "en").startswith("Happy Diwali. With love, from the Sharma family.")
    hi = voice_script(job, r, "hi")
    assert hi.startswith("शुभ दीपावली।") and "की ओर से" in hi


@needs_ffmpeg
def test_final_with_voice_both_languages_and_poster(tmp_path: Path) -> None:
    photos = make_sample_photos(tmp_path / "in", 2)
    job = JobInput(
        photos=photos,
        occasion="birthday",
        duration_s=8,
        aspect="1:1",
        language="both",
        voiceover=True,
    )
    presets, order = load_presets()
    tts = SineTTS()
    res = make_final(
        TemplateFFmpegEngine(tmp_path / "t", tmp_path / "c"),
        None,
        None,
        job,
        "festive",
        tmp_path / "final.mp4",
        tmp_path / "work",
        presets,
        order,
        height=240,
        tts=tts,  # type: ignore[arg-type]
        poster_path=tmp_path / "card.png",
    )
    assert res.voiceover is True and [lang for lang, _ in tts.texts] == ["hi", "en"]
    assert res.poster is not None and res.poster.exists()
    from PIL import Image

    with Image.open(res.poster) as im:
        assert im.size == (1080, 1350)


def test_voice_failure_never_breaks(tmp_path: Path) -> None:
    from pn_studio.pipeline.voice import make_voiceover

    class BrokenTTS:
        def speak(self, *a: object, **k: object) -> Path:
            raise RuntimeError("no voice")

    job = JobInput(photos=[], occasion="eid", voiceover=True)
    assert make_voiceover(BrokenTTS(), job, get_recipe("eid"), tmp_path) is None  # type: ignore[arg-type]
