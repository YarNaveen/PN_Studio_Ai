"""Auto-delete old job files (privacy + disk space). Runs from the worker every hour."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from pn_studio.core.config import Settings
from pn_studio.core.logging import get_logger
from pn_studio.db.models import Job, JobStatus, utcnow
from pn_studio.services.storage import Storage

log = get_logger(__name__)


def retention_days(settings: Settings) -> int:
    r = settings.raw["retention"]
    key = "delete_after_days_prod" if settings.secrets.pn_env == "prod" else "delete_after_days_dev"
    return int(r[key])


def cleanup_old_jobs(engine: Engine, storage: Storage, days: int) -> int:
    """Delete files of jobs older than `days` (not running ones). Returns jobs cleaned."""
    cutoff = utcnow() - timedelta(days=days)
    cleaned = 0
    with Session(engine) as session:
        old = session.exec(
            select(Job).where(
                col(Job.created_at) < cutoff,
                col(Job.status).not_in((*JobStatus.RUNNING, JobStatus.EXPIRED)),
            )
        ).all()
        for job in old:
            storage.delete_job_files(job.id)
            job.status = JobStatus.EXPIRED
            job.progress_message = f"Files deleted after {days} days."
            job.updated_at = utcnow()
            session.add(job)
            cleaned += 1
        session.commit()
    if cleaned:
        log.info("cleanup: deleted files of %d old jobs", cleaned)
    return cleaned
