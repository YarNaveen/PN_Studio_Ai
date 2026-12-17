"""GET /files/{path}?exp=&sig= — serve previews/outputs through signed, expiring links.

No API key here (a <video> tag cannot send headers); the signature is the permission.
No folder listing, and paths can never leave the data folder.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from pn_studio.api.deps import get_storage
from pn_studio.core.errors import NotFoundError
from pn_studio.services.storage import Storage

router = APIRouter(tags=["files"])
SERVABLE = ("previews/", "outputs/")
MEDIA_TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}


@router.get("/files/{rel_path:path}")
def get_file(
    rel_path: str, exp: int, sig: str, storage: Annotated[Storage, Depends(get_storage)]
) -> FileResponse:
    if not rel_path.startswith(SERVABLE) or not storage.verify(rel_path, exp, sig):
        raise HTTPException(403, "This link is not valid (or has expired).")
    try:
        path = storage.abs(rel_path)
    except NotFoundError:
        raise HTTPException(404, "Not found.") from None
    media = MEDIA_TYPES.get(path.suffix.lower())
    if media is None:
        raise HTTPException(404, "Not found.")
    return FileResponse(path, media_type=media, headers={"Cache-Control": "private, max-age=3600"})
