"""GET /api/v1/health — is the app, database and GPU OK?"""

from fastapi import APIRouter
from pydantic import BaseModel

from pn_studio.core.config import get_settings
from pn_studio.db.session import check_db, db_kind, get_engine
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
    queue_length: int  # real value from Phase 5


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    ok, err = check_db(get_engine())
    return HealthResponse(
        status="ok" if ok else "degraded",
        app=s.app_name,
        version=s.version,
        db=DbStatus(ok=ok, kind=db_kind(s.database_url), error=err),
        gpu=get_gpu_info(),
        queue_length=0,
    )
