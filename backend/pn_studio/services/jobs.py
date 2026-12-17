"""Job state changes + the DB-backed queue. Used by the API and the worker.

Queue = jobs whose status is queued_preview / queued_final. The single worker claims the
oldest one with a conditional UPDATE, so two workers can never take the same job.
Redis can replace this later behind the same functions.
"""

from __future__ import annotations

from sqlalchemy import func, update
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from pn_studio.core.errors import ConflictError, NotFoundError
from pn_studio.db.models import Asset, Job, JobStatus, Render, utcnow


def get_job(session: Session, job_id: str) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise NotFoundError(job_id)
    return job


def _set(job: Job, status: str, progress: int = 0, message: str = "") -> None:
    job.status = status
    job.progress = progress
    job.progress_message = message
    job.updated_at = utcnow()


def queue_preview(session: Session, job: Job, max_rounds: int) -> Job:
    """First preview round, or a new round after 'reject'."""
    if job.status not in (JobStatus.UPLOADED, JobStatus.AWAITING_CHOICE):
        raise ConflictError("Previews can't be made right now.")
    if job.preview_round >= max_rounds:
        _set(job, JobStatus.CLOSED_NO_CHOICE, 100, "No more preview rounds.")
        session.add(job)
        session.commit()
        raise ConflictError(f"Only {max_rounds} preview rounds are allowed.")
    job.preview_round += 1
    job.error_message = None
    _set(job, JobStatus.QUEUED_PREVIEW, 0, "Waiting in line...")
    session.add(job)
    session.commit()
    return job


def choose(session: Session, job: Job, option: str) -> Job:
    if job.status != JobStatus.AWAITING_CHOICE:
        raise ConflictError("Please wait for the previews first.")
    render = session.exec(
        select(Render).where(
            Render.job_id == job.id,
            Render.kind == "preview",
            Render.preview_round == job.preview_round,
            Render.option == option,
        )
    ).first()
    if render is None:
        raise ConflictError(f"Option {option} is not available.")
    job.chosen_option = option
    job.chosen_style = render.style
    _set(job, JobStatus.QUEUED_FINAL, 0, "Waiting in line...")
    session.add(job)
    session.commit()
    return job


def cancel(session: Session, job: Job) -> Job:
    if job.status in JobStatus.FINISHED:
        raise ConflictError("This job is already finished.")
    # A running job stops at its next progress step (the worker checks the status).
    _set(job, JobStatus.CANCELLED, job.progress, "Cancelled.")
    session.add(job)
    session.commit()
    return job


def queue_length(session: Session) -> int:
    stmt = select(func.count()).select_from(Job).where(col(Job.status).in_(JobStatus.QUEUED))
    return int(session.exec(stmt).one())


def claim_next(engine: Engine) -> str | None:
    """Take the oldest queued job and mark it as rendering. Returns its id (or None)."""
    with Session(engine) as session:
        candidates = session.exec(
            select(Job)
            .where(col(Job.status).in_(JobStatus.QUEUED))
            .order_by(col(Job.updated_at))
            .limit(5)
        ).all()
        for job in candidates:
            new = (
                JobStatus.RENDERING_PREVIEW
                if job.status == JobStatus.QUEUED_PREVIEW
                else JobStatus.RENDERING_FINAL
            )
            result = session.execute(
                update(Job)
                .where(col(Job.id) == job.id, col(Job.status) == job.status)
                .values(status=new, progress=1, progress_message="Starting...", updated_at=utcnow())
            )
            session.commit()
            if result.rowcount == 1:  # type: ignore[attr-defined]
                return job.id
    return None


def requeue_stuck(engine: Engine) -> int:
    """After a crash/restart: jobs left 'rendering' go back to the queue."""
    with Session(engine) as session:
        n = 0
        for running, queued in (
            (JobStatus.RENDERING_PREVIEW, JobStatus.QUEUED_PREVIEW),
            (JobStatus.RENDERING_FINAL, JobStatus.QUEUED_FINAL),
        ):
            r = session.execute(
                update(Job).where(col(Job.status) == running).values(status=queued, progress=0)
            )
            n += int(r.rowcount)  # type: ignore[attr-defined]
        session.commit()
        return n


def photos_of(session: Session, job_id: str) -> list[Asset]:
    return list(
        session.exec(
            select(Asset)
            .where(Asset.job_id == job_id, Asset.kind == "photo")
            .order_by(col(Asset.order_index))
        ).all()
    )


def renders_of(session: Session, job_id: str) -> list[Render]:
    return list(
        session.exec(
            select(Render).where(Render.job_id == job_id).order_by(col(Render.created_at))
        ).all()
    )
