"""Cinematic mode: prompts, finishing filters, API -> worker -> finished film (mock engine)."""

from __future__ import annotations

import json
from pathlib import Path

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
