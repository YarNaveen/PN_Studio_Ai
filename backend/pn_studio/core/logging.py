"""Logging setup. Every log line carries a job id (or '-' when there is no job).

Usage:
    from pn_studio.core.logging import get_logger, job_context
    log = get_logger(__name__)
    with job_context("abc123"):
        log.info("rendering")   # -> ... [job=abc123] rendering
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path

_job_id: ContextVar[str] = ContextVar("job_id", default="-")

LOG_FORMAT = "%(asctime)s %(levelname)-7s [job=%(job_id)s] %(name)s: %(message)s"


class _JobIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.job_id = _job_id.get()
        return True


@contextmanager
def job_context(job_id: str) -> Iterator[None]:
    """Attach a job id to every log line written inside this block."""
    token = _job_id.set(job_id)
    try:
        yield
    finally:
        _job_id.reset(token)


def setup_logging(log_dir: Path, level: int = logging.INFO) -> None:
    """Log to console and to data/logs/pn_studio.log (rotating, 5 x 5 MB)."""
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if any(getattr(h, "_pn_studio", False) for h in root.handlers):
        return  # already set up
    formatter = logging.Formatter(LOG_FORMAT)
    job_filter = _JobIdFilter()

    file_handler = RotatingFileHandler(
        log_dir / "pn_studio.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8"
    )
    console = logging.StreamHandler()
    handlers: list[logging.Handler] = [file_handler, console]
    for h in handlers:
        h.setFormatter(formatter)
        h.addFilter(job_filter)
        h._pn_studio = True  # type: ignore[attr-defined]  # marker: never add handlers twice
        root.addHandler(h)
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
