"""Talking photo: pipeline, fallbacks (faces stay real), SadTalker wrapper. No GPU needed."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from pn_studio.core.errors import EngineError, ValidationError
from pn_studio.core.tools import probe_duration, probe_video, run_ffmpeg
from pn_studio.engines import registry
from pn_studio.engines.base import TTSEngine
from pn_studio.engines.talking import (
    MockTalkingEngine,
    SadTalkerConfig,
    SadTalkerEngine,
    TalkingEngine,
)
from pn_studio.pipeline.talking import MAX_TEXT, make_talking_photo
from tests.test_api import H, env, jpeg, mock_worker, needs_ffmpeg  # noqa: F401


def tone(path: Path, seconds: float = 1.5) -> Path:
    run_ffmpeg(["-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}", str(path)])
    return path


@pytest.fixture()
def photo(tmp_path: Path) -> Path:
    p = tmp_path / "mum.jpg"
    p.write_bytes(jpeg(size=(801, 601)))  # odd sides + GPS EXIF on purpose
    return p


class FakeTTS(TTSEngine):
    def __init__(self) -> None:
        self.said: list[tuple[str, str]] = []

    def speak(self, text: str, language: str, voice: str | None, out_path: Path) -> Path:
        self.said.append((text, language))
        return tone(out_path)


class BrokenEngine(TalkingEngine):
    name = "broken"

    def speak_photo(self, photo: Path, audio: Path, out_path: Path) -> Path:
        raise EngineError("CUDA blew up")


class FakeAIEngine(MockTalkingEngine):
    name = "fake_ai"  # behaves like the mock but counts as AI


@needs_ffmpeg
def test_mock_talking_photo_with_text(photo: Path, tmp_path: Path) -> None:
    tts = FakeTTS()
    out = tmp_path / "talk.mp4"
    result = make_talking_photo(
        MockTalkingEngine(), photo, out, tmp_path / "w", text="Happy anniversary!",
        language="te", tts=tts,
    )  # fmt: skip
    assert tts.said == [("Happy anniversary!", "te")]
    assert result.ai is False  # the mock is never labelled as AI
    info = probe_video(out)
    assert int(info["width"]) % 2 == 0 and int(info["height"]) % 2 == 0
    assert probe_duration(out) == pytest.approx(1.5, abs=0.3)
    prepared = Image.open(tmp_path / "w" / "photo.jpg")
    assert not prepared.getexif()  # GPS / EXIF stripped


@needs_ffmpeg
def test_engine_failure_falls_back_to_still_photo(photo: Path, tmp_path: Path) -> None:
    audio = tone(tmp_path / "v.wav")
    result = make_talking_photo(BrokenEngine(), photo, tmp_path / "o.mp4", tmp_path / "w",
                                audio=audio)  # fmt: skip
    assert result.ai is False and "CUDA blew up" in result.note
    assert (tmp_path / "o.mp4").exists()


@needs_ffmpeg
def test_face_check_failure_falls_back(photo: Path, tmp_path: Path) -> None:
    audio = tone(tmp_path / "v.wav")
    checked: list[bool] = []

    def bad_face(still: Path, clip: Path) -> tuple[bool, float]:
        checked.append(True)
        return False, 0.2

    result = make_talking_photo(FakeAIEngine(), photo, tmp_path / "o.mp4", tmp_path / "w",
                                audio=audio, face_check=bad_face)  # fmt: skip
    assert checked and result.ai is False and result.face_score == 0.2


@needs_ffmpeg
def test_face_check_pass_keeps_ai(photo: Path, tmp_path: Path) -> None:
    audio = tone(tmp_path / "v.wav")
    result = make_talking_photo(FakeAIEngine(), photo, tmp_path / "o.mp4", tmp_path / "w",
                                audio=audio, face_check=lambda a, b: (True, 0.9))  # fmt: skip
    assert result.ai is True and result.face_score == 0.9


def test_text_rules(photo: Path, tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        make_talking_photo(MockTalkingEngine(), photo, tmp_path / "o.mp4", tmp_path / "w",
                           text="  ", tts=FakeTTS())  # fmt: skip
    with pytest.raises(ValidationError):
        make_talking_photo(MockTalkingEngine(), photo, tmp_path / "o.mp4", tmp_path / "w",
                           text="x" * (MAX_TEXT + 1), tts=FakeTTS())  # fmt: skip


def test_sadtalker_command_and_missing_install(tmp_path: Path) -> None:
    engine = SadTalkerEngine(SadTalkerConfig(root=tmp_path / "nope"), tmp_path)
    assert engine.is_available() is False
    cmd = engine.command(Path("p.jpg"), Path("v.wav"), tmp_path / "r")
    assert cmd[1] == "inference.py"
    assert {"--still", "--enhancer", "gfpgan", "--size", "512", "full"} <= set(cmd)
    with pytest.raises(EngineError, match="not installed"):
        engine.speak_photo(Path("p.jpg"), Path("v.wav"), tmp_path / "o.mp4")


def test_registry_uses_mock_when_not_installed(tmp_path: Path) -> None:
    from pn_studio.core.config import Settings, get_settings

    s = get_settings()
    raw = {**s.raw, "talking": {"engine": "sadtalker", "sadtalker": {"root": str(tmp_path)}}}
    assert isinstance(registry.talking_engine(Settings(raw, s.secrets)), MockTalkingEngine)
    raw["talking"] = {"engine": "mock"}
    assert isinstance(registry.talking_engine(Settings(raw, s.secrets)), MockTalkingEngine)


@needs_ffmpeg
def test_talking_api_to_video(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    client, s, db = env
    r = client.post(
        "/api/v1/talking",
        data={"text": "Happy birthday, Amma!", "language": "te", "consent": "true"},
        files={"photo": ("mum.jpg", jpeg(), "image/jpeg")},
        headers=H,
    )
    assert r.status_code == 201, r.text
    job_id = r.json()["id"]
    assert mock_worker(s, db).run_once()
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert job["status"] == "done", job
    assert client.get(job["final"]["url"]).status_code == 200
    assert (Path(s.path("outputs")) / job_id / "talking.mp4").exists()


def test_talking_api_rules(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    client, *_ = env
    photo = {"photo": ("p.jpg", jpeg(), "image/jpeg")}
    no_consent = client.post("/api/v1/talking", data={"text": "hi"}, files=photo, headers=H)
    assert no_consent.status_code == 422 and "agrees" in no_consent.json()["detail"]
    empty = client.post("/api/v1/talking", data={"consent": "true"}, files=photo, headers=H)
    assert empty.status_code == 422
    form = {"text": "hi", "language": "xx", "consent": "true"}
    bad_lang = client.post("/api/v1/talking", data=form, files=photo, headers=H)
    assert bad_lang.status_code == 422
    bad_audio = client.post(
        "/api/v1/talking", data={"consent": "true"},
        files={**photo, "audio": ("v.exe", b"MZ", "application/octet-stream")}, headers=H,
    )  # fmt: skip
    assert bad_audio.status_code == 422
