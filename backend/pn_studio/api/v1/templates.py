"""GET /templates — occasions, styles, durations and upload limits for the app's forms."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from pn_studio.api.deps import get_app_settings, require_api_key
from pn_studio.api.v1.jobs import DURATIONS
from pn_studio.core.config import Settings
from pn_studio.engines.base import ASPECTS
from pn_studio.pipeline.occasions import LANGUAGE_NAMES, LANGUAGES, all_recipes
from pn_studio.schemas.jobs import OccasionOut, TemplatesOut

router = APIRouter(tags=["templates"], dependencies=[Depends(require_api_key)])


@router.get("/templates", response_model=TemplatesOut)
def templates(settings: Annotated[Settings, Depends(get_app_settings)]) -> TemplatesOut:
    up = settings.raw["uploads"]
    return TemplatesOut(
        occasions=[
            OccasionOut(id=r.id, name=r.name, styles=list(r.styles), title=r.title)
            for r in all_recipes().values()
        ],
        durations=list(DURATIONS),
        aspects=list(ASPECTS),
        languages=list(LANGUAGES),
        language_names=LANGUAGE_NAMES,
        min_photos=int(up["min_photos"]),
        max_photos=int(up["max_photos"]),
        max_mb_per_photo=float(up["max_mb_per_photo"]),
        max_preview_rounds=int(settings.raw["pipeline"]["max_preview_rounds"]),
    )
