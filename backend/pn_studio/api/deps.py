"""Shared FastAPI dependencies: settings, DB session, storage, API-key check."""

from __future__ import annotations

import secrets
from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.engine import Engine
from sqlmodel import Session

from pn_studio.core.config import Settings
from pn_studio.db.models import User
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


def get_current_user(
    request: Request,
    session: Session = Depends(get_session),  # noqa: B008
    authorization: str = Header(default=""),
) -> User | None:
    """The logged-in user (Authorization: Bearer <token>).

    None = anonymous local dev user — only while `auth.require_login` is false."""
    from pn_studio.services.auth import AuthError, user_from_token

    settings: Settings = request.app.state.settings
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token:
        try:
            return user_from_token(session, settings, token.strip())
        except AuthError:
            raise HTTPException(401, "Please log in again.") from None
    if settings.raw["auth"].get("require_login") or settings.secrets.pn_env == "prod":
        raise HTTPException(401, "Please log in.")
    return None


def owner_id(user: User | None) -> str:
    return user.id if user else "local"


def require_admin(user: User | None = Depends(get_current_user)) -> None:  # noqa: B008
    """Admins only. The anonymous dev user counts as admin (local machine only)."""
    if user is not None and not user.is_admin:
        raise HTTPException(403, "Admins only.")
