"""Audit-style activity feed shown on the dashboard ("Recent activity")."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass

from ..database import Database

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Activity:
    id: int
    action: str
    entity_type: str
    entity_id: int | None
    details: str | None
    created_at: str


class ActivityService:
    def __init__(self, db: Database, business_id: int):
        self.db = db
        self.business_id = business_id

    def log(
        self,
        action: str,
        entity_type: str,
        entity_id: int | None = None,
        details: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> None:
        """Record an activity. Pass ``conn`` to write inside the caller's transaction."""
        sql = (
            "INSERT INTO activity_log (business_id, action, entity_type, entity_id, details) "
            "VALUES (?, ?, ?, ?, ?)"
        )
        params = (self.business_id, action, entity_type, entity_id, (details or "")[:300])
        if conn is not None:
            conn.execute(sql, params)
        else:
            with self.db.connect() as own:
                own.execute(sql, params)
        logger.info("Activity: %s %s #%s", action, entity_type, entity_id)

    def recent(self, limit: int = 10) -> list[Activity]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT id, action, entity_type, entity_id, details, created_at "
                "FROM activity_log WHERE business_id = ? ORDER BY id DESC LIMIT ?",
                (self.business_id, max(1, int(limit))),
            ).fetchall()
        return [Activity(**dict(r)) for r in rows]
