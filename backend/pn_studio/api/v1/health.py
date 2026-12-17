"""GET /api/v1/health — is the app, database and GPU OK?"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.api.deps import get_app_settings, get_db_engine
from pn_studio.core.config import Settings
from pn_studio.db.session import check_db, db_kind
from pn_studio.services import jobs as job_service
from pn_studio.services.gpu import GpuInfo, get_gpu_info

router = APIRouter(tags=["health"])


class DbStatus(BaseModel):
    ok: bool
    kind: str  # "postgres" (Supabase) or "sqlite"
    error: str | None = None


class HealthResponse(BaseModel):
    status: str  # "ok" or "degraded"
    app: str
    version: str
    db: DbStatus
    gpu: GpuInfo | None
    queue_length: int  # jobs waiting for the worker


@router.get("/health", response_model=HealthResponse)
def health(
    s: Annotated[Settings, Depends(get_app_settings)],
    engine: Annotated[Engine, Depends(get_db_engine)],
) -> HealthResponse:
    ok, err = check_db(engine)
    queue = 0
    if ok:
        with Session(engine) as session:
            try:
                queue = job_service.queue_length(session)
            except Exception:  # tables not created yet
                queue = 0
    return HealthResponse(
        status="ok" if ok else "degraded",
        app=s.app_name,
        version=s.version,
        db=DbStatus(ok=ok, kind=db_kind(s.database_url), error=err),
        gpu=get_gpu_info(),
        queue_length=queue,
    )
