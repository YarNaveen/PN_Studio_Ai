"""Jobs: upload photos → A/B previews → choose → final video. See docs/API.md."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlmodel import Session, col, func, select

from pn_studio.api.deps import (
    get_app_settings,
    get_current_user,
    get_session,
    get_storage,
    owner_id,
    require_api_key,
)
from pn_studio.core.config import Settings
from pn_studio.core.errors import ConflictError, NotFoundError, ValidationError
from pn_studio.core.logging import get_logger, job_context
from pn_studio.db.models import Asset, Job, JobStatus, Render, User, utcnow
from pn_studio.engines.base import ASPECTS
from pn_studio.pipeline.occasions import LANGUAGES, all_recipes
from pn_studio.schemas.jobs import ChooseIn, JobListOut, JobOut, RenderOut
from pn_studio.services import credits
from pn_studio.services import jobs as svc
from pn_studio.services.storage import Storage
from pn_studio.services.uploads import check_count, save_photo

router = APIRouter(tags=["jobs"], dependencies=[Depends(require_api_key)])
log = get_logger(__name__)
DURATIONS = (15, 30, 60, 90)
MAX_TEXT = 120

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
StorageDep = Annotated[Storage, Depends(get_storage)]
UserDep = Annotated[User | None, Depends(get_current_user)]


def _own_job(session: Session, job_id: str, user: User | None) -> Job:
    """The job, only if it belongs to this user (admins see all). Others get 404."""
    job = svc.get_job(session, job_id)
    if job.user_id != owner_id(user) and not (user and user.is_admin):
        raise NotFoundError(job_id)
    return job


def _max_rounds(s: Settings) -> int:
    return int(s.raw["pipeline"]["max_preview_rounds"])


def _render_out(r: Render, storage: Storage, prefix: str) -> RenderOut:
    return RenderOut(
        id=r.id,
        kind=r.kind,
        option=r.option,
        preview_round=r.preview_round,
        style=r.style,
        url=storage.url(r.path, prefix),
        thumbnail_url=storage.url(r.thumbnail_path, prefix),
        duration_s=r.duration_s,
        resolution=r.resolution,
        ai_generated=r.ai_clips > 0,
        ai_clips=r.ai_clips,
        gpu_seconds=r.gpu_seconds,
        face_score=r.face_score,
        created_at=r.created_at,
    )


def job_out(session: Session, job: Job, storage: Storage, settings: Settings) -> JobOut:
    renders = svc.renders_of(session, job.id)
    prefix = settings.api_prefix
    previews = [
        _render_out(r, storage, prefix)
        for r in renders
        if r.kind == "preview" and r.preview_round == job.preview_round
    ]
    finals = [r for r in renders if r.kind == "final"]
    posters = [r for r in renders if r.kind == "poster"]
    position = None
    if job.status in JobStatus.QUEUED:
        ahead = (
            select(func.count())
            .select_from(Job)
            .where(col(Job.status).in_(JobStatus.QUEUED), col(Job.updated_at) < job.updated_at)
        )
        position = int(session.exec(ahead).one()) + 1
    photo_count = session.exec(
        select(func.count()).select_from(Asset).where(Asset.job_id == job.id)
    ).one()
    return JobOut(
        id=job.id,
        occasion=job.occasion,
        title_text=job.title_text,
        names=job.names,
        date_text=job.date_text,
        language=job.language,
        duration=job.duration,
        aspect=job.aspect,
        status=job.status,
        progress=job.progress,
        progress_message=job.progress_message,
        preview_round=job.preview_round,
        max_preview_rounds=_max_rounds(settings),
        chosen_option=job.chosen_option,
        error_message=job.error_message,
        photo_count=int(photo_count),
        queue_position=position,
        previews=previews,
        final=_render_out(finals[-1], storage, prefix) if finals else None,
        poster=_render_out(posters[-1], storage, prefix) if posters else None,
        voiceover=bool(job.voiceover),
        paid=job.paid is not False,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _clean_text(value: str, field: str, max_len: int = MAX_TEXT) -> str:
    value = " ".join(value.split())  # no newlines / control chars in titles
    if len(value) > max_len:
        raise ValidationError(f"{field} is too long (max {max_len} characters).")
    return value


@router.post("/jobs", response_model=JobOut, status_code=201)
async def create_job(
    session: SessionDep,
    user: UserDep,
    settings: SettingsDep,
    storage: StorageDep,
    photos: Annotated[list[UploadFile], File(description="2-10 photos (jpg/png/webp)")],
    occasion: Annotated[str, Form()],
    consent: Annotated[bool, Form(description="User confirms they may use these photos")],
    title_text: Annotated[str, Form()] = "",
    names: Annotated[str, Form()] = "",
    date_text: Annotated[str, Form()] = "",
    language: Annotated[str, Form()] = "en",
    duration: Annotated[int, Form()] = 15,
    aspect: Annotated[str, Form()] = "9:16",
    voiceover: Annotated[bool, Form(description="Add a spoken greeting")] = False,
    auto_preview: Annotated[bool, Form()] = True,
) -> JobOut:
    up = settings.raw["uploads"]
    if not consent:
        raise ValidationError("Please confirm you have permission to use these photos.")
    if occasion not in all_recipes():
        raise ValidationError("Please choose an occasion from the list.")
    if language not in LANGUAGES:
        raise ValidationError("Please choose one of the listed languages.")
    if duration not in DURATIONS:
        raise ValidationError("Duration must be 15, 30, 60 or 90 seconds.")
    if aspect not in ASPECTS:
        raise ValidationError("Aspect must be 9:16, 16:9 or 1:1.")
    check_count(len(photos), int(up["min_photos"]), int(up["max_photos"]))
    per_day = int(settings.raw["credits"]["free_jobs_per_day"])
    if user is not None and credits.jobs_today(session, user.id) >= per_day:
        raise ConflictError(f"You can make {per_day} films a day. Please come back tomorrow.")

    job = Job(
        occasion=occasion,
        title_text=_clean_text(title_text, "Title"),
        names=_clean_text(names, "Names"),
        date_text=_clean_text(date_text, "Date"),
        language=language,
        duration=duration,
        aspect=aspect,
        voiceover=voiceover,
        user_id=owner_id(user),
        consent_at=utcnow(),
    )
    with job_context(job.id):
        folder = storage.job_dir("uploads", job.id)
        allowed = tuple(str(x).lower() for x in up["allowed_types"])
        assets: list[Asset] = []
        try:
            for i, f in enumerate(photos):
                data = await f.read(int(float(up["max_mb_per_photo"]) * 1024 * 1024) + 1)
                saved = save_photo(
                    data,
                    f.filename or f"photo {i + 1}",
                    folder / f"photo_{i:02d}.jpg",
                    float(up["max_mb_per_photo"]),
                    allowed,
                )
                assets.append(
                    Asset(
                        job_id=job.id,
                        path=storage.rel(saved.path),
                        width=saved.width,
                        height=saved.height,
                        order_index=i,
                    )
                )
        except ValidationError:
            storage.delete_job_files(job.id)
            raise
        job.status = JobStatus.UPLOADED
        session.add(job)
        session.commit()  # job row first (assets reference it)
        session.add_all(assets)
        session.commit()
        log.info("job created: %s, %d photos", occasion, len(assets))
        if auto_preview:
            svc.queue_preview(session, job, _max_rounds(settings))
        session.refresh(job)
        return job_out(session, job, storage, settings)


@router.get("/jobs", response_model=JobListOut)
def list_jobs(
    session: SessionDep,
    user: UserDep,
    settings: SettingsDep,
    storage: StorageDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobListOut:
    mine = col(Job.user_id) == owner_id(user)
    total = int(session.exec(select(func.count()).select_from(Job).where(mine)).one())
    rows = session.exec(
        select(Job).where(mine).order_by(col(Job.created_at).desc()).offset(offset).limit(limit)
    ).all()
    items = [job_out(session, j, storage, settings) for j in rows]
    return JobListOut(items=items, total=total, limit=limit, offset=offset)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(
    job_id: str, user: UserDep, session: SessionDep, settings: SettingsDep, storage: StorageDep
) -> JobOut:
    return job_out(session, _own_job(session, job_id, user), storage, settings)


@router.post("/jobs/{job_id}/preview", response_model=JobOut)
def queue_preview(
    job_id: str, user: UserDep, session: SessionDep, settings: SettingsDep, storage: StorageDep
) -> JobOut:
    job = svc.queue_preview(session, _own_job(session, job_id, user), _max_rounds(settings))
    return job_out(session, job, storage, settings)


@router.post("/jobs/{job_id}/reject", response_model=JobOut)
def reject(
    job_id: str, user: UserDep, session: SessionDep, settings: SettingsDep, storage: StorageDep
) -> JobOut:
    """Neither preview is liked → next round with two new styles (max rounds in settings)."""
    job = _own_job(session, job_id, user)
    if job.status != JobStatus.AWAITING_CHOICE:
        raise ConflictError("Please wait for the previews first.")
    job = svc.queue_preview(session, job, _max_rounds(settings))
    return job_out(session, job, storage, settings)


@router.post("/jobs/{job_id}/choose", response_model=JobOut)
def choose(
    job_id: str,
    body: ChooseIn,
    user: UserDep,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
) -> JobOut:
    job = _own_job(session, job_id, user)
    if user is None:
        job.paid = True  # local dev user: AI motion without credits
    elif body.use_credits:
        if job.status != JobStatus.AWAITING_CHOICE:
            raise ConflictError("Please wait for the previews first.")
        credits.reserve(session, settings, job)
        job.paid = True
    else:
        job.paid = False
    job = svc.choose(session, job, body.option)  # commits the reservation together
    return job_out(session, job, storage, settings)


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
def cancel(
    job_id: str, user: UserDep, session: SessionDep, settings: SettingsDep, storage: StorageDep
) -> JobOut:
    job = _own_job(session, job_id, user)
    if job.status == JobStatus.QUEUED_FINAL:
        credits.settle(session, job, used=False)  # not started yet: give credits back
    job = svc.cancel(session, job)
    return job_out(session, job, storage, settings)
