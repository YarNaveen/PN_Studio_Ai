"""PREVIEW: two cheap template-only options (A and B), 480p, watermarked, ~10 s each.

No GPU is used, so previews take seconds and cost nothing. Round 2 ("show me 2 more")
uses the recipe's next two styles.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pn_studio.core.logging import get_logger
from pn_studio.engines.base import Segment, TemplateEngine
from pn_studio.pipeline.assembler import assemble
from pn_studio.pipeline.job_input import JobInput, ProgressFn, no_progress
from pn_studio.pipeline.occasions import get_recipe

log = get_logger(__name__)
PREVIEW_SECONDS = 10.0
PREVIEW_MAX_PHOTOS = 4  # previews only need a taste of the video


@dataclass
class PreviewResult:
    option: str  # "A" | "B"
    style: str
    path: Path


def make_previews(
    engine: TemplateEngine,
    job: JobInput,
    out_dir: Path,
    round_no: int = 1,
    watermark: str = "PN Studio AI – Preview",
    made_with: str = "Made with PN Studio AI",
    progress: ProgressFn = no_progress,
) -> list[PreviewResult]:
    recipe = get_recipe(job.occasion)
    style_a, style_b = recipe.styles_for_round(round_no)
    photos = job.photos[:PREVIEW_MAX_PHOTOS]
    results: list[PreviewResult] = []
    for i, (option, style) in enumerate((("A", style_a), ("B", style_b))):
        progress(10 + i * 45, f"Designing option {option} ({style})...")
        out = out_dir / f"preview_r{round_no}_{option}.mp4"
        assemble(
            engine,
            job,
            recipe,
            style,
            [Segment(p) for p in photos],
            out,
            duration_s=PREVIEW_SECONDS,
            height=480,
            watermark=watermark,
            made_with=made_with,
            metadata={"title": f"PN Studio preview {option}", "pn_style": style},
        )
        results.append(PreviewResult(option, style, out))
        log.info("preview %s ready (%s)", option, style)
    progress(100, "Your two previews are ready!")
    return results
