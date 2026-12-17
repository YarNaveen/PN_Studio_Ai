"""API response/request models (Pydantic). Kept separate from the DB tables."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class OccasionOut(BaseModel):
    id: str
    name: dict[str, str]
    styles: list[str]
    title: dict[str, str]


class TemplatesOut(BaseModel):
    occasions: list[OccasionOut]
    durations: list[int]
    aspects: list[str]
    languages: list[str]
    language_names: dict[str, str] = {}  # code -> name in its own script
    min_photos: int
    max_photos: int
    max_mb_per_photo: float
    max_preview_rounds: int


class RenderOut(BaseModel):
    id: str
    kind: str
    option: str | None
    preview_round: int
    style: str
    url: str | None
    thumbnail_url: str | None
    duration_s: float
    resolution: str
    ai_generated: bool
    ai_clips: int
    gpu_seconds: float
    face_score: float | None
    created_at: datetime


class JobOut(BaseModel):
    id: str
    occasion: str
    title_text: str
    names: str
    date_text: str
    language: str
    duration: int
    aspect: str
    status: str
    progress: int
    progress_message: str
    preview_round: int
    max_preview_rounds: int
    chosen_option: str | None
    error_message: str | None
    photo_count: int
    queue_position: int | None
    previews: list[RenderOut]  # current round only
    final: RenderOut | None
    poster: RenderOut | None  # greeting card PNG, made with the final film
    voiceover: bool
    paid: bool  # AI motion with credits (no watermark)
    created_at: datetime
    updated_at: datetime


class JobListOut(BaseModel):
    items: list[JobOut]
    total: int
    limit: int
    offset: int


class ChooseIn(BaseModel):
    option: Literal["A", "B"]
    use_credits: bool = True  # False = free version (photo motion + watermark)


class StatsOut(BaseModel):
    users_total: int
    credits_by_reason: dict[str, int]
    jobs_total: int
    jobs_by_status: dict[str, int]
    jobs_last_24h: int
    renders_final: int
    avg_gpu_seconds_per_final: float
    ai_runs: int
    ai_run_failure_rate: float
    face_drift_fallbacks: int
    queue_length: int
