"""OPTIONAL premium cloud engine — STUB ONLY, disabled by default.

The project's rule is free-of-cost: no paid AI API in the core. This class exists only so a
paid provider could be plugged in later behind the same VideoEngine interface, if the owner
ever decides to (config: engines.cloud_provider_enabled = true + provider keys in .env).
"""

from __future__ import annotations

from pathlib import Path

from pn_studio.core.errors import EngineError
from pn_studio.engines.base import VideoEngine


class CloudVideoEngine(VideoEngine):
    name = "cloud_provider"
    model_name = "none"

    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def is_available(self) -> bool:
        return False  # not implemented on purpose

    def animate(
        self, image: Path, prompt: str, seconds: float, resolution: int, seed: int, out_path: Path
    ) -> Path:
        raise EngineError("cloud engine is not implemented (free-of-cost rule)")
