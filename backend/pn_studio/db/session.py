"""Database engine + a health check.

Production/dev DB = Supabase Postgres (DATABASE_URL in .env).
If DATABASE_URL is empty we use a local SQLite file, which tests also use.
"""

from functools import lru_cache
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import create_engine

from pn_studio.core.config import get_settings
from pn_studio.core.logging import get_logger

log = get_logger(__name__)


def make_engine(url: str, connect_timeout_s: int = 5) -> Engine:
    """Create a SQLAlchemy engine for SQLite or Postgres."""
    if url.startswith("sqlite"):
        # Make sure the folder for the SQLite file exists.
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(url, connect_args={"check_same_thread": False})
    # Supabase pooler: pre_ping drops dead connections (free projects pause when idle).
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=2,
        connect_args={"connect_timeout": connect_timeout_s},
    )


@lru_cache
def get_engine() -> Engine:
    s = get_settings()
    return make_engine(s.database_url, int(s.raw["database"].get("connect_timeout_s", 5)))


def db_kind(url: str) -> str:
    """'postgres' or 'sqlite' — safe to show (no password)."""
    return "sqlite" if url.startswith("sqlite") else "postgres"


def check_db(engine: Engine) -> tuple[bool, str | None]:
    """Run SELECT 1. Returns (ok, error_message). Never raises."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:  # health check must never crash
        log.warning("Database check failed: %s", exc.__class__.__name__)
        return False, exc.__class__.__name__
