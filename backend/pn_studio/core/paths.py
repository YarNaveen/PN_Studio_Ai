"""Project paths. Uses pathlib so it works on Windows (dev) and Linux (prod)."""

from pathlib import Path

# backend/pn_studio/core/paths.py -> parents[3] is the project root
PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]
CONFIG_DIR: Path = PROJECT_ROOT / "config"
SETTINGS_FILE: Path = CONFIG_DIR / "settings.yaml"
PRESETS_FILE: Path = CONFIG_DIR / "quality_presets.yaml"
ENV_FILE: Path = PROJECT_ROOT / ".env"


def resolve(relative: str | Path) -> Path:
    """Turn a path from settings.yaml (relative to project root) into an absolute Path."""
    p = Path(relative)
    return p if p.is_absolute() else PROJECT_ROOT / p
