"""GET /admin/stats — simple numbers for the owner: jobs, GPU time, failures, face drift."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, func, select

from pn_studio.api.deps import get_session, require_admin, require_api_key
from pn_studio.db.models import Job, ModelRun, Render, User, utcnow
from pn_studio.schemas.jobs import StatsOut
from pn_studio.services import credits
from pn_studio.services import jobs as svc

router = APIRouter(tags=["admin"], dependencies=[Depends(require_api_key), Depends(require_admin)])


@router.get("/admin/stats", response_model=StatsOut)
def stats(session: Annotated[Session, Depends(get_session)]) -> StatsOut:
    by_status = {
        str(status): int(n)
        for status, n in session.exec(select(Job.status, func.count()).group_by(Job.status)).all()
    }
    since = utcnow() - timedelta(hours=24)
    last_24h = session.exec(
        select(func.count()).select_from(Job).where(col(Job.created_at) >= since)
    ).one()
    finals = session.exec(select(Render).where(Render.kind == "final")).all()
    runs_total = int(session.exec(select(func.count()).select_from(ModelRun)).one())
    runs_failed = int(
        session.exec(
            select(func.count()).select_from(ModelRun).where(col(ModelRun.success).is_(False))
        ).one()
    )
    return StatsOut(
        users_total=int(session.exec(select(func.count()).select_from(User)).one()),
        credits_by_reason=credits.totals(session),
        jobs_total=sum(by_status.values()),
        jobs_by_status=by_status,
        jobs_last_24h=int(last_24h),
        renders_final=len(finals),
        avg_gpu_seconds_per_final=round(sum(r.gpu_seconds for r in finals) / len(finals), 1)
        if finals
        else 0.0,
        ai_runs=runs_total,
        ai_run_failure_rate=round(runs_failed / runs_total, 3) if runs_total else 0.0,
        face_drift_fallbacks=sum(r.ai_fallbacks.count("face drift") for r in finals),
        queue_length=svc.queue_length(session),
    )
