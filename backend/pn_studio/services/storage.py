"""Local file storage (data/ folder) + signed, expiring file URLs.

Swap-able later for S3 / Cloudflare R2: callers only use these functions and store
paths *relative to the data folder* in the database.

Signed URLs: a browser <video src="..."> cannot send the X-API-Key header, so file
links carry `exp` (unix time) and `sig` (HMAC-SHA256). Nothing can be listed, and a
path can never leave the data folder.
"""

from __future__ import annotations

import hashlib
import hmac
import shutil
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from pn_studio.core.config import Settings
from pn_studio.core.errors import NotFoundError
from pn_studio.core.secrets import app_secret

URL_TTL_S = 6 * 3600
JOB_AREAS = ("uploads", "previews", "outputs")


class Storage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = settings.path("data").resolve()
        self._secret: bytes | None = None

    # ---------- paths ----------
    def job_dir(self, area: str, job_id: str) -> Path:
        """data/<area>/<job_id>/ (area = uploads | previews | outputs), created if missing."""
        d = self.settings.path(area) / job_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def work_dir(self, job_id: str) -> Path:
        d = self.settings.path("temp") / "jobs" / job_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def rel(self, path: Path) -> str:
        """Absolute path → 'previews/<job>/x.mp4' (what we keep in the DB)."""
        return path.resolve().relative_to(self.root).as_posix()

    def abs(self, rel_path: str) -> Path:
        """DB path → absolute path. Refuses anything outside the data folder."""
        pure = PurePosixPath(rel_path)
        if pure.is_absolute() or ".." in pure.parts or "\\" in rel_path or ":" in rel_path:
            raise NotFoundError(rel_path)
        p = (self.root / pure).resolve()
        if not p.is_relative_to(self.root) or not p.is_file():
            raise NotFoundError(rel_path)
        return p

    def delete_job_files(self, job_id: str) -> int:
        """Remove every file of a job. Returns the number of folders removed."""
        removed = 0
        dirs = [self.settings.path(a) / job_id for a in JOB_AREAS]
        dirs.append(self.settings.path("temp") / "jobs" / job_id)
        for d in dirs:
            if d.is_dir() and d.resolve().is_relative_to(self.root):
                shutil.rmtree(d, ignore_errors=True)
                removed += 1
        return removed

    # ---------- signed URLs ----------
    def _key(self) -> bytes:
        if self._secret is None:
            self._secret = app_secret(
                self.settings, "file_secret", self.settings.secrets.pn_file_secret
            )
        return self._secret

    def sign(self, rel_path: str, exp: int) -> str:
        msg = f"{rel_path}|{exp}".encode()
        return hmac.new(self._key(), msg, hashlib.sha256).hexdigest()[:32]

    def url(self, rel_path: str | None, prefix: str, ttl_s: int = URL_TTL_S) -> str | None:
        if not rel_path:
            return None
        exp = int(time.time()) + ttl_s
        return f"{prefix}/files/{quote(rel_path)}?exp={exp}&sig={self.sign(rel_path, exp)}"

    def verify(self, rel_path: str, exp: int, sig: str) -> bool:
        if exp < time.time():
            return False
        return hmac.compare_digest(self.sign(rel_path, exp), sig)
