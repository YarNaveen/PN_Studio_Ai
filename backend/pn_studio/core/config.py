"""App configuration.

Two sources:
- `config/settings.yaml`  → normal settings (committed, no secrets)
- `.env`                  → secrets (DATABASE_URL, API keys) — never committed
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

from pn_studio.core.paths import ENV_FILE, SETTINGS_FILE, resolve


class Secrets(BaseSettings):
    """Values read from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    pn_env: str = "dev"
    pn_api_key: str = ""
    pn_file_secret: str = ""  # signs file links; empty = random secret kept in data/db
    pn_jwt_secret: str = ""  # signs login tokens; empty = random secret kept in data/db
    database_url: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""


class Settings:
    """All settings in one object: `settings.yaml` values + secrets."""

    def __init__(self, data: dict[str, Any], secrets: Secrets) -> None:
        self.raw = data
        self.secrets = secrets

    # --- small typed helpers for the values we use most ---
    @property
    def app_name(self) -> str:
        return str(self.raw["app"]["name"])

    @property
    def version(self) -> str:
        return str(self.raw["app"]["version"])

    @property
    def api_prefix(self) -> str:
        return str(self.raw["api"]["prefix"])

    @property
    def cors_origins(self) -> list[str]:
        return list(self.raw["api"].get("cors_origins", []))

    def path(self, key: str) -> Path:
        """Absolute path for an entry in the `paths:` section, e.g. settings.path("logs")."""
        return resolve(self.raw["paths"][key])

    @property
    def database_url(self) -> str:
        """Supabase Postgres URL from .env, else a local SQLite file."""
        if self.secrets.database_url:
            return self.secrets.database_url
        sqlite_file = resolve(self.raw["database"]["sqlite_file"])
        return f"sqlite:///{sqlite_file.as_posix()}"


def load_settings(settings_file: Path = SETTINGS_FILE, secrets: Secrets | None = None) -> Settings:
    """Read settings.yaml + .env. Separate from get_settings() so tests can pass their own."""
    with settings_file.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return Settings(data, secrets or Secrets())


@lru_cache
def get_settings() -> Settings:
    """Cached settings for the running app."""
    return load_settings()
