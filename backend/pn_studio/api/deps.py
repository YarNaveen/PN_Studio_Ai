"""Shared FastAPI dependencies: settings, DB session, storage, API-key check."""

from __future__ import annotations

import secrets
from collections.abc import Iterator

from fastapi import Header, HTTPException, Request
from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.core.config import Settings
from pn_studio.services.storage import Storage


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db_engine(request: Request) -> Engine:
    return request.app.state.db


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.db) as session:
        yield session


def get_storage(request: Request) -> Storage:
    return request.app.state.storage


def configured_key(settings: Settings) -> str:
    """The real API key, or '' when none is set (empty or the .env.example placeholder)."""
    key = settings.secrets.pn_api_key.strip()
    return "" if not key or key.startswith("change-me") else key


def require_api_key(request: Request, x_api_key: str = Header(default="")) -> None:
    """X-API-Key check. Dev without a key = open (the API only listens on 127.0.0.1).
    Prod without a key = everything is refused (fail closed)."""
    settings: Settings = request.app.state.settings
    key = configured_key(settings)
    if not key:
        if settings.secrets.pn_env == "prod":
            raise HTTPException(503, "Server is missing its API key setting.")
        return
    if not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(401, "Missing or wrong API key.")
