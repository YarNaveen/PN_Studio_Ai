"""Download files over HTTPS using the operating system's certificate store (truststore).

Needed because the dev network inspects HTTPS; Python's built-in certificates would fail.
Full TLS verification stays ON.
"""

from __future__ import annotations

import hashlib
import ssl
import urllib.request
from pathlib import Path

from pn_studio.core.logging import get_logger

log = get_logger(__name__)


def _ssl_context() -> ssl.SSLContext:
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:  # Linux servers: default certificates are fine
        return ssl.create_default_context()


def download(url: str, dest: Path, sha256: str | None = None, timeout_s: float = 120) -> Path:
    """Download `url` to `dest` (atomic: .part file then rename). Skips if already present."""
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    log.info("downloading %s", url)
    req = urllib.request.Request(url, headers={"User-Agent": "pn-studio-downloader"})
    digest = hashlib.sha256()
    with (
        urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as r,
        tmp.open("wb") as f,
    ):
        while chunk := r.read(1 << 20):
            f.write(chunk)
            digest.update(chunk)
    if sha256 and digest.hexdigest() != sha256:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"checksum mismatch for {dest.name}")
    tmp.replace(dest)
    return dest
