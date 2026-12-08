"""Logging setup: rotating file log plus console output.

Every module uses ``logging.getLogger(__name__)``; all of them sit under the
``compliance_assistant`` logger configured here.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "compliance_assistant"
_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def setup_logging(log_dir: Path, level: str = "INFO") -> logging.Logger:
    """Configure the package logger once (safe to call on every Streamlit rerun)."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if getattr(logger, "_configured", False):
        return logger

    formatter = logging.Formatter(_FORMAT)
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError as exc:  # read-only FS etc. - keep running with console logs
        logging.getLogger(__name__).warning("File logging disabled: %s", exc)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.setLevel(logging.WARNING)
    logger.addHandler(console)

    logger.propagate = False
    logger._configured = True  # type: ignore[attr-defined]
    logger.info("Logging initialised (level=%s, dir=%s)", level, log_dir)
    return logger
