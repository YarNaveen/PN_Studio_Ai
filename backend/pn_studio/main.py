"""FastAPI app factory.

Run (from the project root):
    .venv\\Scripts\\python -m uvicorn pn_studio.main:app --app-dir backend --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from pn_studio.api.v1 import health
from pn_studio.core.config import get_settings
from pn_studio.core.logging import get_logger, setup_logging


def create_app() -> FastAPI:
    s = get_settings()
    setup_logging(s.path("logs"))
    app = FastAPI(title=s.app_name, version=s.version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix=s.api_prefix)
    get_logger(__name__).info("%s %s started", s.app_name, s.version)
    return app


app = create_app()
