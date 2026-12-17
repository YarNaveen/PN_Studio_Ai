"""Turn a JobInput + style + segments into a ReelSpec and render it with the template engine."""

from __future__ import annotations

from pathlib import Path

from pn_studio.engines.base import ReelSpec, Segment, TemplateEngine, TextCard
from pn_studio.pipeline.job_input import JobInput
from pn_studio.pipeline.occasions import Recipe, localized


def title_card(job: JobInput, recipe: Recipe, seconds: float = 3.0) -> TextCard:
    lines = (
        [job.title_text.strip()]
        if job.title_text.strip()
        else localized(recipe.title, job.language)
    )
    if job.names.strip():
        lines.append(job.names.strip())
    if job.date_text.strip():
        lines.append(job.date_text.strip())
    return TextCard(lines, seconds)


def outro_card(job: JobInput, recipe: Recipe, made_with: str, seconds: float = 3.0) -> TextCard:
    lines = localized(recipe.outro, job.language)
    if made_with:
        lines.append(made_with)
    return TextCard(lines, seconds)


def assemble(
    engine: TemplateEngine,
    job: JobInput,
    recipe: Recipe,
    style: str,
    segments: list[Segment],
    out_path: Path,
    *,
    duration_s: float,
    height: int,
    watermark: str | None,
    made_with: str,
    metadata: dict[str, str] | None = None,
    voiceover: Path | None = None,
) -> Path:
    short = duration_s <= 12
    spec = ReelSpec(
        segments=segments,
        out_path=out_path,
        style=style,
        aspect=job.aspect,
        duration_s=duration_s,
        height=height,
        title=title_card(job, recipe, 2.2 if short else 3.0),
        outro=outro_card(job, recipe, made_with, 2.0 if short else 3.0),
        watermark=watermark,
        metadata=metadata or {},
        voiceover=voiceover,
    )
    return engine.build_reel(spec)
