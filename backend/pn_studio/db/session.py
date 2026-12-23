"""Database engine + a health check.

Production/dev DB = Supabase Postgres (DATABASE_URL in .env).
If DATABASE_URL is empty we use a local SQLite file, which tests also use.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, create_engine

from pn_studio.core.config import get_settings
from pn_studio.core.logging import get_logger

log = get_logger(__name__)


def make_engine(url: str, connect_timeout_s: int = 5, ca_file: str = "") -> Engine:
    """Create a SQLAlchemy engine for SQLite or Postgres."""
    if url.startswith("sqlite"):
        # Make sure the folder for the SQLite file exists.
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn: Any, _record: Any) -> None:
            # Postgres always checks foreign keys; make SQLite (tests) do the same.
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

        return engine
    url, connect_args = postgres_driver(url, connect_timeout_s, ca_file)
    # Supabase pooler: pre_ping drops dead connections (free projects pause when idle).
    return create_engine(
        url, pool_pre_ping=True, pool_size=5, max_overflow=2, connect_args=connect_args
    )


def _psycopg_loads() -> bool:
    try:
        import psycopg  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


def postgres_driver(
    url: str, connect_timeout_s: int = 5, ca_file: str = ""
) -> tuple[str, dict[str, Any]]:
    """psycopg (fast, C) when it loads; else pg8000 (pure Python, no DLLs).

    Windows App Control on the dev laptop started blocking psycopg's `pq` DLL; pg8000 needs
    no native files. Both connect over TLS to Supabase."""
    scheme, sep, rest = url.partition("://")
    if not sep or (scheme.endswith("+psycopg") and _psycopg_loads()):
        return url, {"connect_timeout": connect_timeout_s}
    if scheme in ("postgresql", "postgres") and _psycopg_loads():
        return f"postgresql+psycopg://{rest}", {"connect_timeout": connect_timeout_s}
    log.info("database: psycopg unavailable -> pure-Python pg8000 driver")
    return f"postgresql+pg8000://{rest}", {
        "timeout": connect_timeout_s,
        "ssl_context": _tls_context(ca_file),
    }


def _tls_context(ca_file: str = "") -> Any:
    """Always encrypted. Supabase signs its database certificate with its own root CA:
    set DATABASE_CA_FILE in .env (the CA file from the Supabase dashboard) to verify it.
    Without it we encrypt without verifying - the same as psycopg's default sslmode=prefer."""
    import ssl

    if ca_file.strip():
        return ssl.create_default_context(cafile=ca_file)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


@lru_cache
def get_engine() -> Engine:
    s = get_settings()
    return make_engine(
        s.database_url,
        int(s.raw["database"].get("connect_timeout_s", 5)),
        s.secrets.database_ca_file,
    )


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


def init_db(engine: Engine) -> None:
    """Create our tables if missing (no migrations tool yet: tables only ever get added).

    On Supabase every table in `public` is also reachable through its REST API with the
    anon key. We switch on Row Level Security with no policies, so only our backend
    (which connects as the database owner) can read or write them.
    """
    from pn_studio.db import models

    SQLModel.metadata.create_all(engine)
    add_missing_columns(engine)
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            for table in models.ALL_TABLES:
                conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))


def add_missing_columns(engine: Engine) -> list[str]:
    """Tiny additive migration: new nullable model fields get added to existing tables.
    (Columns are never renamed or dropped here - use a real migration tool for that.)"""
    from sqlalchemy import inspect

    added: list[str] = []
    insp = inspect(engine)
    for table in SQLModel.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in have:
                continue
            col_type = col.type.compile(dialect=engine.dialect)
            try:
                with engine.begin() as conn:
                    conn.execute(
                        text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}')
                    )
            except Exception:
                # API and worker start together: the other one may have just added it.
                fresh = {c["name"] for c in inspect(engine).get_columns(table.name)}
                if col.name in fresh:
                    continue
                raise
            added.append(f"{table.name}.{col.name}")
            log.info("database: added column %s.%s", table.name, col.name)
    return added
