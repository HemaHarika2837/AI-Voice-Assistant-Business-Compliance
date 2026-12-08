"""SQLite persistence layer.

* One short-lived connection per unit of work (safe with Streamlit's threads).
* Foreign keys enforced; money stored as INTEGER paise.
* ``initialize()`` is idempotent: it creates tables, indexes and a default
  business profile, and records the schema version in ``PRAGMA user_version``.
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .exceptions import StorageError

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1
DEFAULT_BUSINESS_NAME = "My Business"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS businesses (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT    NOT NULL,
    gstin            TEXT    UNIQUE,
    state            TEXT,
    business_type    TEXT,
    filing_frequency TEXT    NOT NULL DEFAULT 'Monthly'
                     CHECK (filing_frequency IN ('Monthly', 'Quarterly (QRMP)', 'Composition')),
    email            TEXT,
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS receipts (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id       INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    vendor_name       TEXT    NOT NULL,
    receipt_date      TEXT    NOT NULL,
    amount_paise      INTEGER NOT NULL CHECK (amount_paise >= 0),
    gst_paise         INTEGER NOT NULL DEFAULT 0 CHECK (gst_paise >= 0),
    category          TEXT    NOT NULL,
    notes             TEXT,
    original_filename TEXT,
    stored_filename   TEXT    UNIQUE,
    file_size         INTEGER,
    mime_type         TEXT,
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_receipts_business_date ON receipts (business_id, receipt_date);
CREATE INDEX IF NOT EXISTS idx_receipts_category      ON receipts (business_id, category);

CREATE TABLE IF NOT EXISTS reminders (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id  INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    title        TEXT    NOT NULL,
    description  TEXT,
    category     TEXT    NOT NULL DEFAULT 'Other',
    due_date     TEXT    NOT NULL,
    priority     TEXT    NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High')),
    status       TEXT    NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed')),
    completed_at TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_reminders_business_status_due ON reminders (business_id, status, due_date);

CREATE TABLE IF NOT EXISTS conversations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    session_id  TEXT    NOT NULL,
    role        TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT    NOT NULL,
    source      TEXT,
    input_mode  TEXT    NOT NULL DEFAULT 'text' CHECK (input_mode IN ('text', 'voice')),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations (business_id, session_id, id);

CREATE TABLE IF NOT EXISTS activity_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    action      TEXT    NOT NULL,
    entity_type TEXT    NOT NULL,
    entity_id   INTEGER,
    details     TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_activity_business ON activity_log (business_id, id DESC);
"""


class Database:
    """Thin wrapper around an SQLite file."""

    def __init__(self, path: Path | str):
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection inside a transaction (commit on success, rollback on error)."""
        try:
            conn = sqlite3.connect(self.path, timeout=10)
        except sqlite3.Error as exc:
            logger.exception("Could not open database %s", self.path)
            raise StorageError("Could not open the database.") from exc
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            logger.warning("Integrity error: %s", exc)
            raise StorageError(f"Data integrity error: {exc}") from exc
        except sqlite3.Error as exc:
            conn.rollback()
            logger.exception("Database error")
            raise StorageError("A database error occurred. Please try again.") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> int:
        """Create schema if needed and return the default business id."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            row = conn.execute("SELECT id FROM businesses ORDER BY id LIMIT 1").fetchone()
            if row is None:
                cur = conn.execute(
                    "INSERT INTO businesses (name) VALUES (?)", (DEFAULT_BUSINESS_NAME,)
                )
                business_id = int(cur.lastrowid)
                logger.info("Created default business profile id=%s", business_id)
            else:
                business_id = int(row["id"])
        logger.info("Database ready at %s (schema v%s)", self.path, SCHEMA_VERSION)
        return business_id

    def schema_version(self) -> int:
        with self.connect() as conn:
            return int(conn.execute("PRAGMA user_version").fetchone()[0])

    def table_counts(self) -> dict[str, int]:
        tables = ("businesses", "receipts", "reminders", "conversations", "activity_log")
        with self.connect() as conn:
            return {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}
