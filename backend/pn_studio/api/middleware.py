"""HTTP hardening: request ids, security headers, body size cap, rate limits, safe 500s.

Rate limits are in memory (one API process). With several API processes (Phase 10) they move
to Redis behind the same `RateLimiter` interface.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from pn_studio.core.logging import get_logger

log = get_logger(__name__)
Next = Callable[[Request], Awaitable[Response]]

# (path prefix, method or "*", requests, per seconds) — first match wins.
DEFAULT_RULES: list[tuple[str, str, int, float]] = [
    ("/auth/login", "POST", 10, 60),  # slow down password guessing
    ("/auth/register", "POST", 5, 600),
    ("/credits/buy", "POST", 10, 60),
    ("/jobs", "POST", 20, 60),  # uploads + actions
    ("/cinematic", "POST", 20, 60),  # GPU work
    ("/talking", "POST", 20, 60),
    ("/files/", "*", 600, 60),  # videos load in many range requests
    ("", "*", 240, 60),  # everything else
]


class RateLimiter:
    """Sliding-window counter per (client, rule)."""

    def __init__(self, rules: list[tuple[str, str, int, float]]) -> None:
        self.rules = rules
        self.hits: dict[tuple[str, int], list[float]] = {}
        self.lock = threading.Lock()

    def check(self, client: str, path: str, method: str) -> float | None:
        """None = allowed, else seconds to wait."""
        for i, (prefix, meth, limit, window) in enumerate(self.rules):
            if path.startswith(prefix) and meth in ("*", method):
                now = time.monotonic()
                with self.lock:
                    q = [t for t in self.hits.get((client, i), []) if now - t < window]
                    if len(q) >= limit:
                        self.hits[(client, i)] = q
                        return max(1.0, window - (now - q[0]))
                    q.append(now)
                    self.hits[(client, i)] = q
                    if len(self.hits) > 50_000:  # never grow without bound
                        self.hits.clear()
                return None
        return None


def install(app: FastAPI, api_prefix: str, max_body_mb: float, limiter: RateLimiter) -> None:
    @app.middleware("http")
    async def harden(request: Request, call_next: Next) -> Response:
        rid = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:12]
        path = request.url.path.removeprefix(api_prefix)
        client = request.client.host if request.client else "?"

        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > max_body_mb * 1024 * 1024:
            return JSONResponse(
                {"detail": f"Upload is too big (max {max_body_mb:.0f} MB in total)."},
                status_code=413,
                headers={"X-Request-ID": rid},
            )
        if request.url.path.startswith(api_prefix):
            wait = limiter.check(client, path, request.method)
            if wait is not None:
                return JSONResponse(
                    {"detail": "Too many requests. Please wait a moment and try again."},
                    status_code=429,
                    headers={"Retry-After": str(int(wait)), "X-Request-ID": rid},
                )
        try:
            response = await call_next(request)
        except Exception:  # last safety net: never leak a stack trace to the user
            log.exception("unhandled error on %s %s (request %s)", request.method, path, rid)
            response = JSONResponse(
                {"detail": f"Something went wrong on our side. Reference: {rid}"},
                status_code=500,
            )
        response.headers["X-Request-ID"] = rid
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response
