"""Persistent chat history.

Messages are grouped by ``session_id`` (one per "conversation"). The latest
conversation is restored after an app restart.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from ..database import Database
from ..exceptions import ValidationError
from ..validators import validate_choice

logger = logging.getLogger(__name__)

MAX_MESSAGE_CHARS = 8000


@dataclass(frozen=True)
class Message:
    id: int
    session_id: str
    role: str
    content: str
    source: str | None
    input_mode: str
    created_at: str


class ConversationService:
    def __init__(self, db: Database, business_id: int):
        self.db = db
        self.business_id = business_id

    @staticmethod
    def new_session_id() -> str:
        return uuid.uuid4().hex

    def latest_session_id(self) -> str | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT session_id FROM conversations WHERE business_id = ? ORDER BY id DESC LIMIT 1",
                (self.business_id,),
            ).fetchone()
        return row["session_id"] if row else None

    def add_message(
        self, session_id: str, role: str, content: str, source: str | None = None, input_mode: str = "text"
    ) -> Message:
        if not session_id:
            raise ValidationError("Session id is required.")
        role = validate_choice(role, ("user", "assistant"), "Role")
        input_mode = validate_choice(input_mode, ("text", "voice"), "Input mode")
        text = (content or "").strip()
        if not text:
            raise ValidationError("Message cannot be empty.")
        text = text[:MAX_MESSAGE_CHARS]
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO conversations (business_id, session_id, role, content, source, input_mode) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (self.business_id, session_id, role, text, source, input_mode),
            )
            row = conn.execute("SELECT * FROM conversations WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _to_message(row)

    def history(self, session_id: str, limit: int = 200) -> list[Message]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM (SELECT * FROM conversations WHERE business_id = ? AND session_id = ? "
                "ORDER BY id DESC LIMIT ?) ORDER BY id",
                (self.business_id, session_id, int(limit)),
            ).fetchall()
        return [_to_message(r) for r in rows]

    def sessions(self, limit: int = 20) -> list[dict]:
        """Past conversations with their first question as a title."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.session_id,
                       MIN(c.created_at) AS started_at,
                       COUNT(*)          AS messages,
                       (SELECT content FROM conversations f
                         WHERE f.session_id = c.session_id AND f.role = 'user'
                         ORDER BY f.id LIMIT 1) AS title
                  FROM conversations c
                 WHERE c.business_id = ?
                 GROUP BY c.session_id
                 ORDER BY MAX(c.id) DESC
                 LIMIT ?
                """,
                (self.business_id, int(limit)),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_session(self, session_id: str) -> int:
        with self.db.connect() as conn:
            cur = conn.execute(
                "DELETE FROM conversations WHERE business_id = ? AND session_id = ?", (self.business_id, session_id)
            )
        logger.info("Cleared %s messages from a conversation", cur.rowcount)
        return cur.rowcount

    def clear_all(self) -> int:
        with self.db.connect() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE business_id = ?", (self.business_id,))
        return cur.rowcount

    def count(self) -> int:
        with self.db.connect() as conn:
            return int(
                conn.execute("SELECT COUNT(*) FROM conversations WHERE business_id = ?", (self.business_id,)).fetchone()[0]
            )


def _to_message(row) -> Message:
    d = dict(row)
    d.pop("business_id", None)
    return Message(**d)
