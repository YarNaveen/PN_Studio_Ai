"""Cinematic mode: prompts, finishing filters, API -> worker -> finished film (mock engine)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from pn_studio.core.config import Settings
from pn_studio.core.tools import probe_video
from pn_studio.pipeline.cinematic import (
    CAMERAS,
    LOOKS,
    FilmSpec,
    Shot,
    build_prompt,
    finish_filters,
)
from tests.test_api import H, env, jpeg, mock_worker, needs_ffmpeg  # noqa: F401

Env = tuple[TestClient, Settings, Engine]


def test_prompt_has_camera_look_and_face_rules() -> None:
    text = build_prompt(Shot("a couple dancing", camera="orbit_left", look="wedding"))
    assert CAMERAS["orbit_left"].prompt in text and LOOKS["wedding"].prompt in text
    assert "faces unchanged" not in text  # text-only shot: no real face to protect
    with_photo = build_prompt(Shot("a couple dancing", image=Path("p.jpg")))
    assert "faces unchanged" in with_photo


def test_finish_filters_letterbox_only_for_wide() -> None:
    wide = finish_filters(FilmSpec([], aspect="16:9", height=720), "noir")
    tall = finish_filters(FilmSpec([], aspect="9:16", height=720), "noir")
    assert "drawbox" in wide and "drawbox" not in tall
    assert "scale=1280:720" in wide and "scale=720:1280" in tall and "hue=s=0" in wide


@needs_ffmpeg
def test_cinematic_api_to_film(env: Env) -> None:  # noqa: F811
    client, s, db = env
    presets = client.get("/api/v1/cinematic/presets", headers=H).json()
    assert {"push_in", "drone"} <= {c["id"] for c in presets["cameras"]}
    shots = [{"prompt": "fireworks over a city", "camera": "crane_up"},
             {"prompt": "lamps glowing", "camera": "push_in"}]  # fmt: skip
    r = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps(shots), "look": "warm_film", "seconds": "3"},
        headers=H,
    )
    assert r.status_code == 201, r.text
    job_id = r.json()["id"]
    assert r.json()["status"] == "queued_final"

    worker = mock_worker(s, db)
    assert worker.run_once()
    job = client.get(f"/api/v1/jobs/{job_id}", headers=H).json()
    assert job["status"] == "done", job
    final = job["final"]
    assert final and final["url"]
    video = client.get(final["url"])
    assert video.status_code == 200
    out = Path(s.path("outputs")) / job_id / "cinematic.mp4"
    info = probe_video(out)
    assert info["width"] == "1280" and info["height"] == "720"


def test_cinematic_validation(env: Env) -> None:  # noqa: F811
    client, *_ = env
    bad = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps([{"prompt": "x", "camera": "warp_speed"}])},
        headers=H,
    )
    assert bad.status_code == 422 and "camera" in bad.json()["detail"]
    no_consent = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps([{"prompt": "x"}])},
        files={"image": ("p.jpg", jpeg(), "image/jpeg")},
        headers=H,
    )
    assert no_consent.status_code == 422


def test_director_turns_wedding_idea_into_story() -> None:
    from pn_studio.pipeline.director import auto_story, strip_instruction

    idea = (
        "create one cinematic weddding videos, with indian culture and make it in "
        "beautifull mandapam, and peoples, and other with make it celebrating"
    )
    shots = auto_story([{"prompt": idea, "camera": "push_in"}], 4)
    assert len(shots) == 4
    text = " ".join(s["prompt"] for s in shots).lower()
    assert "mandapam" in text and "guests" in text and "dancing" in text
    assert "create" not in text  # instructions never reach the model
    assert len({s["camera"] for s in shots}) == 4  # varied camera moves
    real = "a tiger walking slowly through tall golden grass at sunset near a river"
    assert auto_story(
        [{"prompt": "Create a cinematic video of " + real, "camera": "pan_left"}]
    ) == [{"prompt": real, "camera": "pan_left"}]
    assert strip_instruction("Make a video of a temple at dawn") == "a temple at dawn"


def test_plan_endpoint(env: Env) -> None:  # noqa: F811
    client, *_ = env
    r = client.post("/api/v1/cinematic/plan", json={"idea": "Diwali night", "shots": 3}, headers=H)
    assert r.status_code == 200 and len(r.json()["shots"]) == 3


def test_long_film_plan_and_cost(env: Env) -> None:  # noqa: F811
    from pn_studio.api.v1.cinematic import film_cost
    from pn_studio.pipeline.director import plan_story

    client, s, db = env
    presets = client.get("/api/v1/cinematic/presets", headers=H).json()
    assert presets["lengths"] == [10, 30, 60] and presets["max_shots"] == 36
    story = plan_story("south indian wedding with family", 36)
    assert len(story) == 36 and len({p.prompt for p in story}) == 36
    assert story[0].camera == "drone" and story[-1].camera == "crane_up"  # opening + finale
    assert "happy faces" not in " ".join(p.prompt for p in plan_story("a tiger in a forest", 12))
    price = int(s.raw["credits"]["final_ai_cost"])
    assert film_cost(s.raw, 4) == price and film_cost(s.raw, 36) == 9 * price
    r = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps([{"prompt": "wedding in India"}]), "seconds": "5",
              "length": "60"},
        headers=H,
    )  # fmt: skip
    assert r.status_code == 201, r.text
    from sqlmodel import Session

    from pn_studio.db.models import Job

    with Session(db) as ss:
        planned = json.loads(ss.get(Job, r.json()["id"]).params)["shots"]  # type: ignore[union-attr]
    assert len(planned) == 12  # one line per window of a 1 minute take
    assert len({sh["camera"] for sh in planned}) >= 5  # not one camera move repeated
    bad = client.post("/api/v1/cinematic", data={"shots": json.dumps([{"prompt": "x"}]),
                                                  "length": "999"}, headers=H)  # fmt: skip
    assert bad.status_code == 422


@needs_ffmpeg
def test_film_resumes_and_joins_many_shots(tmp_path: Path) -> None:
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.pipeline.cinematic import make_film

    shots = [Shot(f"scene {i}", seconds=1.0, seed=i) for i in range(10)]  # > JOIN_GROUP
    spec = FilmSpec(shots, height=240, ai_resolution=240, auto_music=False, grain=False)
    engine = MockVideoEngine()
    first = make_film(engine, spec, tmp_path / "w", tmp_path / "film.mp4")
    assert len(engine.calls) == 10 and first.video.exists()
    assert probe_video(first.video)["height"] == "240"
    again = MockVideoEngine()  # e.g. the worker restarted: nothing is filmed twice
    make_film(again, spec, tmp_path / "w", tmp_path / "film2.mp4")
    assert again.calls == []
    spec.shots[3] = Shot("a different scene", seconds=1.0, seed=3)  # changed -> re-filmed
    third = MockVideoEngine()
    make_film(third, spec, tmp_path / "w", tmp_path / "film3.mp4")
    assert len(third.calls) == 1


@needs_ffmpeg
def test_continuous_take_is_one_video(env: Env, tmp_path: Path) -> None:  # noqa: F811
    """Owner: one single video of the chosen length, never separate shots joined together."""
    from pn_studio.core.tools import probe_duration
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.pipeline.cinematic import make_film, windows_for
    from pn_studio.pipeline.director import plan_story

    plan = plan_story("wedding in india with people celebrating", windows_for(30))
    shots = [Shot(p.prompt, camera=p.camera, look="wedding", seed=7) for p in plan]
    spec = FilmSpec(shots, height=240, ai_resolution=240, continuous=True, length=30,
                    auto_music=False, grain=False)  # fmt: skip
    engine = MockVideoEngine()
    result = make_film(engine, spec, tmp_path / "w", tmp_path / "take.mp4")
    assert len(engine.calls) == 1  # ONE generation
    assert engine.calls[0]["seconds"] == 30
    assert len(result.prompts) == 6 == windows_for(30)  # one line per ~5 s window
    assert probe_duration(result.video) == pytest.approx(30, abs=0.5)

    client, s, db = env
    r = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps([{"prompt": "Diwali night"}]), "length": "10"},
        headers=H,
    )
    assert r.status_code == 201, r.text
    assert r.json()["duration"] == 10
    assert r.json()["title_text"] == "Diwali night"  # the user's idea, not a planned scene
    assert mock_worker(s, db).run_once()
    out = Path(s.path("outputs")) / r.json()["id"] / "cinematic.mp4"
    assert probe_duration(out) == pytest.approx(10, abs=0.5)


@needs_ffmpeg
def test_face_drift_gets_a_retake_before_fallback(tmp_path: Path) -> None:
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.pipeline.cinematic import make_film

    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg())
    spec = FilmSpec([Shot("family smiling", image=photo, seed=7)], height=240,
                    ai_resolution=240, continuous=True, length=4, auto_music=False)  # fmt: skip
    verdicts = iter([(False, 0.2), (True, 0.8)])  # 1st take drifts, the re-take is fine
    engine = MockVideoEngine()
    guard = lambda p, c: next(verdicts)  # noqa: E731
    result = make_film(engine, spec, tmp_path / "w", tmp_path / "o.mp4",
                       face_guard=guard, fallback=MockVideoEngine())  # fmt: skip
    assert [c["seed"] for c in engine.calls] == [7, 1007]
    assert result.ai_shots == 1 and not result.fallbacks and result.face_scores == [0.2, 0.8]


@needs_ffmpeg
def test_photo_without_face_gets_real_ai_motion(env: Env) -> None:  # noqa: F811
    """No slideshow zoom for landscapes / products: only faces need protecting."""
    from pn_studio.engines.mock_engine import MockVideoEngine
    from pn_studio.worker import Engines, Worker
    from tests.test_api import PassingFaceChecker

    client, s, db = env
    checker = PassingFaceChecker()
    checker.has_face = False
    ai = MockVideoEngine()
    engines = Engines(video=lambda _s, _a: ai, face_checker=lambda _s: checker)  # type: ignore[arg-type,return-value]
    r = client.post(
        "/api/v1/cinematic",
        data={"shots": json.dumps([{"prompt": "temple at sunrise"}]), "length": "10",
              "consent": "true"},
        files={"image": ("temple.jpg", jpeg(), "image/jpeg")},
        headers=H,
    )  # fmt: skip
    assert r.status_code == 201, r.text
    assert Worker(s, db, engines).run_once()
    assert len(ai.calls) == 1 and ai.calls[0]["image"] is not None  # the AI engine animated it
    job = client.get(f"/api/v1/jobs/{r.json()['id']}", headers=H).json()
    assert job["status"] == "done" and job["final"]["ai_clips"] == 1


def test_continuous_take_lines_flow_without_cuts() -> None:
    from pn_studio.pipeline.cinematic import Shot, flow_prompt
    from pn_studio.pipeline.director import plan_story

    plan = plan_story("wedding in india with people celebrating", 12)
    lines = [flow_prompt(Shot(p.prompt, camera=p.camera), i) for i, p in enumerate(plan)]
    assert lines[0].startswith("Wide establishing shot")  # the opening sets the scene
    for line in lines[1:]:
        assert line.startswith("In the same unbroken shot, the camera moves on to reveal ")
        lower = line.lower()
        assert "close-up of" not in lower and "detail shot" not in lower
        assert "reaction shot" not in lower
