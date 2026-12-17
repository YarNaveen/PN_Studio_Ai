"""Local text-to-speech with Piper (free, offline, runs on CPU — the GPU stays free).

Voices are downloaded once from Hugging Face (rhasspy/piper-voices) into data/models/piper/.
Voice licences differ — see config/settings.yaml `tts.voices` and docs/DECISIONS.md #45.
"""

from __future__ import annotations

import wave
from pathlib import Path

from pn_studio.core.download import download
from pn_studio.core.errors import EngineError
from pn_studio.core.logging import get_logger
from pn_studio.engines.base import TTSEngine

log = get_logger(__name__)
HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"


def voice_url(voice: str) -> str:
    """'hi_IN-priyamvada-medium' -> .../hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium"""
    locale, name, quality = voice.split("-", 2)
    return f"{HF_BASE}/{locale.split('_')[0]}/{locale}/{name}/{quality}/{voice}"


class PiperTTSEngine(TTSEngine):
    def __init__(self, models_dir: Path, voices: dict[str, str]) -> None:
        self.dir = models_dir / "piper"
        self.voices = voices  # language -> voice name, e.g. {"en": "en_GB-alba-medium"}
        self._loaded: dict[str, object] = {}

    def is_available(self) -> bool:
        try:
            import piper  # noqa: F401
        except ImportError:
            return False
        return True

    def _model(self, voice: str) -> Path:
        onnx = self.dir / f"{voice}.onnx"
        for suffix in (".onnx", ".onnx.json"):
            target = self.dir / f"{voice}{suffix}"
            if not target.exists():
                log.info("downloading Piper voice %s%s", voice, suffix)
                download(voice_url(voice) + suffix, target)
        return onnx

    def speak(self, text: str, language: str, voice: str | None, out_path: Path) -> Path:
        name = voice or self.voices.get(language) or self.voices.get("en")
        if not name:
            raise EngineError(f"no voice configured for language '{language}'")
        try:
            from piper import PiperVoice
        except ImportError as exc:
            raise EngineError("Piper TTS is not installed") from exc
        if name not in self._loaded:
            self._loaded[name] = PiperVoice.load(str(self._model(name)))
        piper_voice = self._loaded[name]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with wave.open(str(out_path), "wb") as wav:
                piper_voice.synthesize_wav(text, wav)  # type: ignore[attr-defined]
        except Exception as exc:  # native phonemizer errors, blocked DLLs, ...
            raise EngineError(f"Piper failed: {exc}") from exc
        log.info("voice-over %s (%s, %d chars)", out_path.name, name, len(text))
        return out_path
