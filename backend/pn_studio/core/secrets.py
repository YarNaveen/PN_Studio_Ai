"""App secrets that may be generated: use the .env value, else a random one kept in data/db/.

data/ is git-ignored, so generated secrets never reach the public repo.
"""

from __future__ import annotations

import secrets

from pn_studio.core.config import Settings


def app_secret(settings: Settings, name: str, configured: str = "") -> bytes:
    """`configured` (from .env) wins; otherwise data/db/<name>.txt (created once, 64 hex chars)."""
    if configured:
        return configured.encode()
    f = settings.path("db") / f"{name}.txt"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32), encoding="utf-8")
    return f.read_text(encoding="utf-8").strip().encode()
