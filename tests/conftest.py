"""Shared fixtures: every test gets an isolated temp database and upload folder."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compliance_assistant.config import Settings  # noqa: E402
from compliance_assistant.container import build_container  # noqa: E402
from compliance_assistant.services.ai_service import AIService  # noqa: E402

# Smallest valid file signatures for upload tests
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PDF_BYTES = b"%PDF-1.4\n%test\n"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key=None,
        gemini_model="gemini-2.5-flash",
        ai_timeout_seconds=10,
        database_path=tmp_path / "test.db",
        upload_dir=tmp_path / "uploads",
        log_dir=tmp_path / "logs",
        log_level="DEBUG",
        max_upload_mb=1,
        speech_language="en-IN",
    )


@pytest.fixture
def app(settings):
    """Fully wired application container in offline AI mode."""
    return build_container(settings, ai=AIService())
