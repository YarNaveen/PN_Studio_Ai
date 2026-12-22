"""Build engines from config (config/settings.yaml → engines: ...)."""

from __future__ import annotations

from typing import Any

import yaml

from pn_studio.core.config import Settings
from pn_studio.core.paths import PRESETS_FILE, resolve
from pn_studio.engines.base import TTSEngine, VideoEngine
from pn_studio.engines.cloud_provider import CloudVideoEngine
from pn_studio.engines.local_wangp import LocalWanGPEngine, WanGPConfig
from pn_studio.engines.mock_engine import MockVideoEngine
from pn_studio.engines.talking import (
    MockTalkingEngine,
    SadTalkerConfig,
    SadTalkerEngine,
    TalkingEngine,
)
from pn_studio.engines.template_ffmpeg import TemplateFFmpegEngine
from pn_studio.safety.face_check import FaceChecker


def load_presets() -> tuple[dict[str, dict[str, Any]], list[str]]:
    data = yaml.safe_load(PRESETS_FILE.read_text(encoding="utf-8"))
    return data["presets"], list(data["order"])


def video_engine(settings: Settings, aspect: str = "16:9") -> VideoEngine:
    name = settings.raw["engines"]["video"]
    if name == "mock":
        return MockVideoEngine()
    if name == "cloud_provider":
        return CloudVideoEngine(bool(settings.raw["engines"].get("cloud_provider_enabled")))
    w = settings.raw["wangp"]
    cfg = WanGPConfig(
        root=resolve(w["root"]),
        model_type=w["model_type"],
        profile=str(w["profile"]),
        attention=w["attention"],
        fps=int(w["fps"]),
        timeout_s=float(w["timeout_s"]),
        extra_cli_args=tuple(str(a) for a in w.get("extra_cli_args", [])),
        persistent=bool(w.get("persistent", True)),
        idle_shutdown_s=float(w.get("idle_shutdown_s", 600)),
        model_dirs=tuple(str(d) for d in w.get("model_dirs", [])),  # relative to WanGP root
    )
    return LocalWanGPEngine(cfg, settings.path("temp"), aspect=aspect)


def template_engine(settings: Settings) -> TemplateFFmpegEngine:
    return TemplateFFmpegEngine(settings.path("temp"), settings.path("temp") / "cache")


def face_checker(settings: Settings) -> FaceChecker:
    return FaceChecker(
        resolve(settings.raw.get("models_dir", "data/models")),
        float(settings.raw["pipeline"]["face_similarity_threshold"]),
    )


def tts_engine(settings: Settings) -> TTSEngine | None:
    """Piper voice-over engine, or None when switched off / not installed."""
    if settings.raw["engines"].get("tts", "none") != "piper":
        return None
    from pn_studio.engines.tts_piper import PiperTTSEngine

    voices = dict(settings.raw.get("tts", {}).get("voices", {}))
    engine = PiperTTSEngine(resolve(settings.raw.get("models_dir", "data/models")), voices)
    return engine if engine.is_available() else None


def talking_engine(settings: Settings) -> TalkingEngine:
    """Talking-photo engine (SadTalker), or the mock when off / not installed."""
    t = settings.raw.get("talking", {})
    if t.get("engine", "mock") != "sadtalker":
        return MockTalkingEngine()
    st = t.get("sadtalker", {})
    cfg = SadTalkerConfig(
        root=resolve(st.get("root", "engine/SadTalker")),
        size=int(st.get("size", 512)),
        enhancer=st.get("enhancer") or None,
        preprocess=str(st.get("preprocess", "full")),
        still=bool(st.get("still", True)),
        expression_scale=float(st.get("expression_scale", 1.0)),
        timeout_s=float(st.get("timeout_s", 1200)),
    )
    engine = SadTalkerEngine(cfg, settings.path("temp"))
    return engine if engine.is_available() else MockTalkingEngine()
