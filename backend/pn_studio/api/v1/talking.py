"""Talking photo API: one photo + a message (typed or recorded) -> the photo says it.

A talking photo is a normal job (occasion = "talking", settings in Job.params), so the
queue, progress, job page, credits and file links all work unchanged.
"""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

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
from pn_studio.pipeline.occasions import SINGLE_LANGUAGES
from pn_studio.pipeline.talking import MAX_TEXT
from pn_studio.schemas.jobs import JobOut
from pn_studio.services import credits
from pn_studio.services.uploads import save_photo

router = APIRouter(tags=["talking"], dependencies=[Depends(require_api_key)])
log = get_logger(__name__)
TALKING = "talking"
AUDIO_TYPES = ("wav", "mp3", "m4a", "ogg", "webm", "aac")
MAX_AUDIO_MB = 10


@router.post("/talking", response_model=JobOut, status_code=201)
async def create_talking(
    session: SessionDep,
    user: UserDep,
    settings: SettingsDep,
    storage: StorageDep,
    photo: Annotated[UploadFile, File(description="one clear photo of one face")],
    text: Annotated[str, Form(description="what the photo should say")] = "",
    language: Annotated[str, Form()] = "en",
    consent: Annotated[bool, Form()] = False,
    audio: Annotated[UploadFile | None, File(description="optional voice recording")] = None,
) -> JobOut:
    if not consent:
        raise ValidationError(
            "Please confirm the person in the photo (or their family) agrees to this."
        )
    has_audio = audio is not None and bool(audio.filename)
    clean = _clean_text(text, "Message", max_len=MAX_TEXT)
    if not has_audio and not clean:
        raise ValidationError("Write a message or add a voice recording.")
    if language not in SINGLE_LANGUAGES:
        raise ValidationError("Please choose a voice language from the list.")
    ext = ""
    if has_audio and audio is not None:
        ext = (audio.filename or "").rsplit(".", 1)[-1].lower()
        if ext not in AUDIO_TYPES:
            raise ValidationError("Voice recordings can be " + ", ".join(AUDIO_TYPES) + ".")
    per_day = int(settings.raw["credits"]["free_jobs_per_day"])
    if user is not None and credits.jobs_today(session, user.id) >= per_day:
        raise ConflictError(f"You can make {per_day} videos a day. Please come back tomorrow.")

    job = Job(
        occasion=TALKING,
        title_text=(clean or "Voice message")[:120],
        aspect="1:1",
        duration=30,
        language=language,
        user_id=owner_id(user),
        paid=True,
        consent_at=utcnow(),
    )
    with job_context(job.id):
        up = settings.raw["uploads"]
        data = await photo.read(int(float(up["max_mb_per_photo"]) * 1024 * 1024) + 1)
        saved = save_photo(
            data,
            photo.filename or "photo",
            storage.job_dir("uploads", job.id) / "photo_00.jpg",
            float(up["max_mb_per_photo"]),
            tuple(str(x).lower() for x in up["allowed_types"]),
        )
        audio_rel = None
        if has_audio and audio is not None:
            raw = await audio.read(MAX_AUDIO_MB * 1024 * 1024 + 1)
            if len(raw) > MAX_AUDIO_MB * 1024 * 1024:
                raise ValidationError(f"The recording must be under {MAX_AUDIO_MB} MB.")
            target = storage.job_dir("uploads", job.id) / f"voice.{ext}"
            target.write_bytes(raw)
            audio_rel = storage.rel(target)
        job.params = json.dumps({"text": clean, "language": language, "audio": audio_rel})
        if user is not None:
            credits.reserve(session, settings, job)  # 409 if not enough credits
        job.status = JobStatus.QUEUED_FINAL
        job.progress_message = "Waiting for the GPU..."
        session.add(job)
        session.commit()
        session.add(
            Asset(job_id=job.id, path=storage.rel(saved.path), width=saved.width,
                  height=saved.height)
        )  # fmt: skip
        session.commit()
        log.info("talking job: language=%s, recording=%s", language, has_audio)
        session.refresh(job)
        return job_out(session, job, storage, settings)
