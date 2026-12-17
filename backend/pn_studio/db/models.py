"""Database tables (SQLModel). See docs/DATA_MODEL.md.

Table names start with `pn_` so they never clash with other tables in the shared
Supabase database (the M&M app may live in the same project later).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)  # timezone-aware UTC (works the same on SQLite + Postgres)


def new_id() -> str:
    return uuid.uuid4().hex


class JobStatus:
    """All job states. Flow: docs/DATA_MODEL.md."""

    CREATED = "created"
    UPLOADED = "uploaded"
    QUEUED_PREVIEW = "queued_preview"
    RENDERING_PREVIEW = "rendering_preview"
    AWAITING_CHOICE = "awaiting_choice"
    QUEUED_FINAL = "queued_final"
    RENDERING_FINAL = "rendering_final"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"
    CLOSED_NO_CHOICE = "closed_no_choice"
    EXPIRED = "expired"  # files deleted by the cleanup job

    QUEUED = (QUEUED_PREVIEW, QUEUED_FINAL)
    RUNNING = (RENDERING_PREVIEW, RENDERING_FINAL)
    FINISHED = (DONE, FAILED, CANCELLED, CLOSED_NO_CHOICE, EXPIRED)


class User(SQLModel, table=True):
    __tablename__ = "pn_users"

    id: str = Field(default_factory=new_id, primary_key=True)
    name: str = ""
    email: str | None = Field(default=None, index=True)
    plan: str = "free"
    credit_balance: int = 0  # unused: the balance is the sum of pn_credit_ledger
    password_hash: str | None = None  # scrypt; never the password itself
    is_admin: bool | None = None
    created_at: datetime = Field(default_factory=utcnow)


class Job(SQLModel, table=True):
    __tablename__ = "pn_jobs"

    id: str = Field(default_factory=new_id, primary_key=True)
    user_id: str = Field(default="local", index=True)
    occasion: str
    title_text: str = ""
    names: str = ""
    date_text: str = ""
    language: str = "en"
    duration: int = 15
    aspect: str = "9:16"
    style_pref: str | None = None
    status: str = Field(default=JobStatus.CREATED, index=True)
    progress: int = 0
    progress_message: str = ""
    preview_round: int = 0
    chosen_option: str | None = None
    chosen_style: str | None = None
    seed: int | None = None
    voiceover: bool | None = None  # added in Phase 7 (nullable: added to existing tables)
    paid: bool | None = None  # Phase 8: True = AI motion with credits, no watermark
    credits_reserved: int | None = None
    params: str | None = None  # JSON settings for non-occasion modes (cinematic)
    consent_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utcnow, index=True)
    updated_at: datetime = Field(default_factory=utcnow)


class Asset(SQLModel, table=True):
    __tablename__ = "pn_assets"

    id: str = Field(default_factory=new_id, primary_key=True)
    job_id: str = Field(foreign_key="pn_jobs.id", index=True)
    kind: str = "photo"  # photo | music | voice
    path: str  # relative to the project data dir
    width: int = 0
    height: int = 0
    has_face: bool | None = None
    order_index: int = 0


class Render(SQLModel, table=True):
    __tablename__ = "pn_renders"

    id: str = Field(default_factory=new_id, primary_key=True)
    job_id: str = Field(foreign_key="pn_jobs.id", index=True)
    kind: str  # preview | final | poster
    option: str | None = None  # A | B
    preview_round: int = 0
    style: str = ""
    status: str = "done"
    path: str = ""
    thumbnail_path: str | None = None
    duration_s: float = 0.0
    resolution: str = ""
    engine_used: str = "template_ffmpeg"
    ai_clips: int = 0
    ai_fallbacks: str = ""  # why photos used Ken Burns instead, e.g. "photo 2: face drift"
    gpu_seconds: float = 0.0
    face_score: float | None = None
    created_at: datetime = Field(default_factory=utcnow)


class ModelRun(SQLModel, table=True):
    """Cost / performance log: one row per AI engine call."""

    __tablename__ = "pn_model_runs"

    id: str = Field(default_factory=new_id, primary_key=True)
    render_id: str = Field(foreign_key="pn_renders.id", index=True)
    engine: str
    model_name: str = ""
    seconds_requested: float = 0.0
    gpu_seconds: float = 0.0
    vram_peak_mb: int | None = None
    seed: int = 0
    success: bool = False
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class CreditLedger(SQLModel, table=True):
    """Stub until Phase 8 (credits)."""

    __tablename__ = "pn_credit_ledger"

    id: str = Field(default_factory=new_id, primary_key=True)
    user_id: str = Field(index=True)
    change: int
    reason: str  # bonus | purchase | reserve | release | spend | refund
    job_id: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


ALL_TABLES = ["pn_users", "pn_jobs", "pn_assets", "pn_renders", "pn_model_runs", "pn_credit_ledger"]
