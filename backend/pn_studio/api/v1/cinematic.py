"""Cinematic mode API: text (or one photo) -> AI shots with camera moves and a film look.

A cinematic film is a normal job (occasion = "cinematic") whose settings live in Job.params,
so the queue, progress, job page, credits and file links all work unchanged.
"""

from __future__ import annotations

import json
import math
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel

from pn_studio.api.deps import owner_id, require_api_key
from pn_studio.api.v1.jobs import (
    SessionDep,
    SettingsDep,
    StorageDep,
    UserDep,
    _clean_text,
    job_out,
)
from pn_studio.core.errors import ConflictError, ValidationError
from pn_studio.core.logging import get_logger, job_context
from pn_studio.db.models import Asset, Job, JobStatus, utcnow
from pn_studio.engines.base import ASPECTS
from pn_studio.pipeline.cinematic import CAMERAS, LOOKS, windows_for
from pn_studio.pipeline.director import auto_story, plan_story
from pn_studio.schemas.jobs import JobOut
from pn_studio.services import credits
from pn_studio.services.uploads import save_photo

router = APIRouter(tags=["cinematic"], dependencies=[Depends(require_api_key)])
log = get_logger(__name__)
CINEMATIC = "cinematic"
MAX_SHOTS = 36  # 3 minutes of 5 s shots
SECONDS = (3.0, 4.0, 5.0)  # per shot; longer films = more shots
LENGTHS = (10, 30, 60)  # one continuous take of this many seconds (no cuts)
SHOTS_PER_PRICE = 4  # one "final film" price buys 4 shots
QUALITY = ("best", "hd", "fast")  # see config/settings.yaml cinematic.qualities


class PresetOut(BaseModel):
    id: str
    label: str


class ShotOut(BaseModel):
    prompt: str
    camera: str


class PlanIn(BaseModel):
    idea: str
    shots: int = 4


class PlanOut(BaseModel):
    shots: list[ShotOut]


class CinematicPresetsOut(BaseModel):
    cameras: list[PresetOut]
    looks: list[PresetOut]
    seconds: list[float]
    max_shots: int
    lengths: list[int]
    cost: int  # credits per SHOTS_PER_PRICE shots
    shots_per_price: int


@router.get("/cinematic/presets", response_model=CinematicPresetsOut)
def presets(settings: SettingsDep) -> CinematicPresetsOut:
    return CinematicPresetsOut(
        cameras=[PresetOut(id=k, label=v.label) for k, v in CAMERAS.items()],
        looks=[PresetOut(id=k, label=v.label) for k, v in LOOKS.items()],
        seconds=list(SECONDS),
        max_shots=MAX_SHOTS,
        lengths=list(LENGTHS),
        cost=int(settings.raw["credits"]["final_ai_cost"]),
        shots_per_price=SHOTS_PER_PRICE,
    )


def film_cost(settings_raw: dict[str, object], shots: int) -> int:
    """Credits for a film: one final price per 4 shots (a 3-minute film = 9 prices)."""
    price = int(settings_raw["credits"]["final_ai_cost"])  # type: ignore[index]
    return price * max(1, math.ceil(shots / SHOTS_PER_PRICE))


@router.post("/cinematic/plan", response_model=PlanOut)
def plan(body: PlanIn) -> PlanOut:
    """One idea -> several detailed shots the user can edit before generating."""
    idea = _clean_text(body.idea, "Idea", max_len=400)
    if not idea:
        raise ValidationError("Write your idea first.")
    shots = plan_story(idea, max(1, min(body.shots, MAX_SHOTS)))
    return PlanOut(shots=[ShotOut(prompt=p.prompt, camera=p.camera) for p in shots])


@router.post("/cinematic", response_model=JobOut, status_code=201)
async def create_cinematic(
    session: SessionDep,
    user: UserDep,
    settings: SettingsDep,
    storage: StorageDep,
    shots: Annotated[str, Form(description='JSON: [{"prompt": "...", "camera": "push_in"}]')],
    look: Annotated[str, Form()] = "blockbuster",
    aspect: Annotated[str, Form()] = "16:9",
    seconds: Annotated[float, Form()] = 4.0,
    letterbox: Annotated[bool, Form()] = True,
    quality: Annotated[str, Form(description="best, hd or fast")] = "hd",
    story: Annotated[bool, Form(description="turn a one-line idea into several shots")] = True,
    length: Annotated[int, Form(description="one continuous take: 10, 30 or 60 seconds")] = 0,
    camera: Annotated[
        str, Form(description="one camera move for the whole film; empty = auto")
    ] = "",
    consent: Annotated[bool, Form()] = False,
    image: Annotated[UploadFile | None, File(description="optional photo = first frame")] = None,
) -> JobOut:
    try:
        items = json.loads(shots)
        assert isinstance(items, list)
    except (ValueError, AssertionError) as exc:
        raise ValidationError("Shots must be a list.") from exc
    clean = []
    for i, it in enumerate(items[:MAX_SHOTS]):
        prompt = _clean_text(str(it.get("prompt", "")), f"Shot {i + 1}", max_len=400)
        move = str(it.get("camera", "push_in"))  # not `camera`: that's the whole-film override
        if not prompt:
            continue
        if move not in CAMERAS:
            raise ValidationError(f"Shot {i + 1}: unknown camera move.")
        clean.append({"prompt": prompt, "camera": move})
    if not clean:
        raise ValidationError("Describe at least one shot.")
    idea = clean[0]["prompt"]  # the user's own words = the film's title in the gallery
    if length and length not in LENGTHS:
        raise ValidationError("Length must be 10 seconds, 30 seconds or 1 minute.")
    # One continuous take: the director writes one line per ~5 s window of the video.
    count = min(windows_for(length), MAX_SHOTS) if length else 4
    if story:
        if length and len(clean) == 1 and count > 1:
            # A chosen length always wins: even a detailed description becomes a story.
            clean = [{"prompt": p.prompt, "camera": p.camera}
                     for p in plan_story(clean[0]["prompt"], count)]  # fmt: skip
        else:
            clean = auto_story(clean, count)
    if camera:
        if camera not in CAMERAS:
            raise ValidationError("Please choose a camera move from the list.")
        clean = [{**sh, "camera": camera} for sh in clean]
    if quality not in QUALITY:
        raise ValidationError("Quality must be best, hd or fast.")
    if look not in LOOKS:
        raise ValidationError("Please choose a look from the list.")
    if aspect not in ASPECTS:
        raise ValidationError("Aspect must be 9:16, 16:9 or 1:1.")
    if seconds not in SECONDS:
        raise ValidationError("Each shot can be 3, 4 or 5 seconds.")
    has_image = image is not None and bool(image.filename)
    if has_image and not consent:
        raise ValidationError("Please confirm you have permission to use this photo.")
    per_day = int(settings.raw["credits"]["free_jobs_per_day"])
    if user is not None and credits.jobs_today(session, user.id) >= per_day:
        raise ConflictError(f"You can make {per_day} films a day. Please come back tomorrow.")

    job = Job(
        occasion=CINEMATIC,
        title_text=idea[:120],
        aspect=aspect,
        duration=int(length or seconds * len(clean)),
        user_id=owner_id(user),
        paid=True,
        consent_at=utcnow() if has_image else None,
        params=json.dumps(
            {
                "shots": clean,
                "look": look,
                "seconds": seconds,
                "letterbox": letterbox,
                "quality": quality,
                "length": length,  # > 0: one continuous take of this many seconds
            }
        ),
    )
    with job_context(job.id):
        asset = None
        if has_image and image is not None:
            up = settings.raw["uploads"]
            data = await image.read(int(float(up["max_mb_per_photo"]) * 1024 * 1024) + 1)
            saved = save_photo(
                data,
                image.filename or "photo",
                storage.job_dir("uploads", job.id) / "photo_00.jpg",
                float(up["max_mb_per_photo"]),
                tuple(str(x).lower() for x in up["allowed_types"]),
            )
            asset = Asset(
                job_id=job.id, path=storage.rel(saved.path), width=saved.width, height=saved.height
            )
        if user is not None:
            credits.reserve(session, settings, job, film_cost(settings.raw, len(clean)))
        job.status = JobStatus.QUEUED_FINAL
        job.progress_message = "Waiting for the GPU..."
        session.add(job)
        session.commit()
        if asset is not None:
            session.add(asset)
            session.commit()
        log.info("cinematic job: %d shots, look=%s, photo=%s", len(clean), look, has_image)
        session.refresh(job)
        return job_out(session, job, storage, settings)
