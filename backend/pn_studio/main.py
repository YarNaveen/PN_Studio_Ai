"""FastAPI app factory.

Run (from the project root):
    .venv\\Scripts\\python -m uvicorn pn_studio.main:app --app-dir backend --reload
The worker runs separately:  .venv\\Scripts\\python -m pn_studio.worker
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Engine

from pn_studio.api import middleware
from pn_studio.api.v1 import admin, auth, cinematic, files, health, jobs, talking, templates
from pn_studio.core.config import Settings, check_backends, get_settings
from pn_studio.core.errors import ConflictError, NotFoundError, PNStudioError, ValidationError
from pn_studio.core.logging import get_logger, setup_logging
from pn_studio.db.session import check_db, get_engine, init_db
from pn_studio.services.storage import Storage

log = get_logger(__name__)
STATUS = {ValidationError: 422, NotFoundError: 404, ConflictError: 409}


def create_app(settings: Settings | None = None, db: Engine | None = None) -> FastAPI:
    s = settings or get_settings()
    check_backends(s)
    engine = db or get_engine()
    setup_logging(s.path("logs"))
    app = FastAPI(title=s.app_name, version=s.version)
    app.state.settings = s
    app.state.db = engine
    app.state.storage = Storage(s)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["X-API-Key", "Content-Type", "Authorization"],
    )

    up = s.raw["uploads"]
    middleware.install(
        app,
        s.api_prefix,
        max_body_mb=float(up["max_photos"]) * float(up["max_mb_per_photo"]) + 5,
        limiter=middleware.RateLimiter(
            [] if not s.raw["api"].get("rate_limits", True) else middleware.DEFAULT_RULES
        ),
    )

    @app.exception_handler(PNStudioError)
    async def friendly_error(_req: Request, exc: PNStudioError) -> JSONResponse:
        code = next((c for t, c in STATUS.items() if isinstance(exc, t)), 500)
        if code == 500:
            log.error("unhandled app error: %s", exc)
        return JSONResponse({"detail": exc.user_message}, status_code=code)

    for router in (
        health.router,
        templates.router,
        auth.router,
        jobs.router,
        cinematic.router,
        talking.router,
        files.router,
        admin.router,
    ):
        app.include_router(router, prefix=s.api_prefix)

    ok, err = check_db(engine)
    if ok:
        init_db(engine)
    else:
        log.warning("database not reachable at start (%s); tables not checked", err)
    log.info("%s %s started", s.app_name, s.version)
    return app


app = create_app()
