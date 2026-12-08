"""Central configuration loaded from environment variables / ``.env``.

Secrets (the Gemini API key) are only ever read from the environment and are
never written to logs or rendered in the UI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Values that people commonly leave in .env by mistake; treat them as "not set".
_PLACEHOLDER_PREFIXES = ("your_", "<", "changeme", "xxx")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, "").strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        value = default
    return max(minimum, min(maximum, value))


def _resolve_path(raw: str | None, default: str) -> Path:
    path = Path(raw.strip()) if raw and raw.strip() else Path(default)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _clean_api_key(raw: str | None) -> str | None:
    if not raw:
        return None
    key = raw.strip().strip('"').strip("'")
    if not key or key.lower().startswith(_PLACEHOLDER_PREFIXES):
        return None
    return key


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    gemini_api_key: str | None
    gemini_model: str
    ai_timeout_seconds: int
    database_path: Path
    upload_dir: Path
    log_dir: Path
    log_level: str
    max_upload_mb: int
    speech_language: str

    @property
    def ai_enabled(self) -> bool:
        return self.gemini_api_key is not None

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def __repr__(self) -> str:  # never print the key
        key_state = "set" if self.gemini_api_key else "missing"
        return (
            f"Settings(gemini_api_key=<{key_state}>, gemini_model={self.gemini_model!r}, "
            f"database_path={str(self.database_path)!r})"
        )


def load_settings(env_file: Path | None = None) -> Settings:
    """Build settings from the environment (optionally loading a .env file first)."""
    load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)
    return Settings(
        gemini_api_key=_clean_api_key(os.getenv("GEMINI_API_KEY")),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        ai_timeout_seconds=_env_int("AI_TIMEOUT_SECONDS", 30, 5, 120),
        database_path=_resolve_path(os.getenv("DATABASE_PATH"), "data/compliance.db"),
        upload_dir=_resolve_path(os.getenv("UPLOAD_DIR"), "data/uploads"),
        log_dir=_resolve_path(os.getenv("LOG_DIR"), "logs"),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        max_upload_mb=_env_int("MAX_UPLOAD_MB", 5, 1, 50),
        speech_language=os.getenv("SPEECH_LANGUAGE", "en-IN").strip() or "en-IN",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide cached settings. Call ``get_settings.cache_clear()`` in tests."""
    return load_settings()
