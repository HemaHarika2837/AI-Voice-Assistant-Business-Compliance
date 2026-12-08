"""Compliance reminders: CRUD, status tracking and upcoming/overdue queries."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

from ..database import Database
from ..exceptions import NotFoundError, ValidationError
from ..validators import clean_multiline, clean_text, parse_date, validate_choice
from .activity_service import ActivityService

logger = logging.getLogger(__name__)

REMINDER_CATEGORIES = (
    "GSTR-1", "GSTR-3B", "GSTR-9 (Annual)", "CMP-08", "GSTR-4", "PMT-06 (QRMP payment)",
    "GST Payment", "TDS/TCS", "E-invoice / E-way bill", "Registration / Amendment", "Other",
)
PRIORITIES = ("Low", "Medium", "High")
STATUSES = ("pending", "completed")


@dataclass(frozen=True)
class Reminder:
    id: int
    title: str
    description: str | None
    category: str
    due_date: date
    priority: str
    status: str
    completed_at: str | None
    created_at: str
    updated_at: str

    @property
    def is_completed(self) -> bool:
        return self.status == "completed"

    def days_until_due(self, today: date | None = None) -> int:
        return (self.due_date - (today or date.today())).days

    def is_overdue(self, today: date | None = None) -> bool:
        return not self.is_completed and self.days_until_due(today) < 0


@dataclass(frozen=True)
class ReminderStats:
    total: int
    pending: int
    completed: int
    overdue: int
    due_this_week: int


def _row_to_reminder(row) -> Reminder:
    data = dict(row)
    data.pop("business_id", None)
    data["due_date"] = date.fromisoformat(data["due_date"])
    return Reminder(**data)


class ReminderService:
    def __init__(self, db: Database, business_id: int, activity: ActivityService):
        self.db = db
        self.business_id = business_id
        self.activity = activity

    # ----------------------------------------------------------- validation --
    @staticmethod
    def _validate(title, due_date, category, priority, description):
        return (
            clean_text(title, "Title", max_length=120),
            parse_date(due_date, "Due date"),
            validate_choice(category, REMINDER_CATEGORIES, "Category"),
            validate_choice(priority, PRIORITIES, "Priority"),
            clean_multiline(description, "Description", max_length=500),
        )

    # ----------------------------------------------------------------- CRUD --
    def create(
        self,
        title: str,
        due_date: date | str,
        category: str = "Other",
        priority: str = "Medium",
        description: str | None = None,
    ) -> Reminder:
        title, due, category, priority, description = self._validate(
            title, due_date, category, priority, description
        )
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (business_id, title, description, category, due_date, priority) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (self.business_id, title, description, category, due.isoformat(), priority),
            )
            reminder_id = int(cur.lastrowid)
            self.activity.log("Added", "reminder", reminder_id, f"{title} (due {due:%d %b %Y})", conn=conn)
        logger.info("Reminder %s created", reminder_id)
        return self.get(reminder_id)

    def get(self, reminder_id: int) -> Reminder:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM reminders WHERE id = ? AND business_id = ?",
                (int(reminder_id), self.business_id),
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Reminder #{reminder_id} not found.")
        return _row_to_reminder(row)

    def update(
        self,
        reminder_id: int,
        *,
        title: str,
        due_date: date | str,
        category: str,
        priority: str,
        description: str | None = None,
    ) -> Reminder:
        self.get(reminder_id)  # raises NotFoundError
        title, due, category, priority, description = self._validate(
            title, due_date, category, priority, description
        )
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE reminders SET title = ?, description = ?, category = ?, due_date = ?, "
                "priority = ?, updated_at = datetime('now') WHERE id = ? AND business_id = ?",
                (title, description, category, due.isoformat(), priority, int(reminder_id), self.business_id),
            )
            self.activity.log("Edited", "reminder", int(reminder_id), title, conn=conn)
        return self.get(reminder_id)

    def set_status(self, reminder_id: int, status: str) -> Reminder:
        status = validate_choice(status, STATUSES, "Status")
        reminder = self.get(reminder_id)
        completed_at_sql = "datetime('now')" if status == "completed" else "NULL"
        with self.db.connect() as conn:
            conn.execute(
                f"UPDATE reminders SET status = ?, completed_at = {completed_at_sql}, "
                "updated_at = datetime('now') WHERE id = ? AND business_id = ?",
                (status, int(reminder_id), self.business_id),
            )
            action = "Completed" if status == "completed" else "Reopened"
            self.activity.log(action, "reminder", int(reminder_id), reminder.title, conn=conn)
        return self.get(reminder_id)

    def mark_completed(self, reminder_id: int) -> Reminder:
        return self.set_status(reminder_id, "completed")

    def mark_pending(self, reminder_id: int) -> Reminder:
        return self.set_status(reminder_id, "pending")

    def delete(self, reminder_id: int) -> None:
        reminder = self.get(reminder_id)
        with self.db.connect() as conn:
            conn.execute(
                "DELETE FROM reminders WHERE id = ? AND business_id = ?",
                (int(reminder_id), self.business_id),
            )
            self.activity.log("Deleted", "reminder", int(reminder_id), reminder.title, conn=conn)
        logger.info("Reminder %s deleted", reminder_id)

    # -------------------------------------------------------------- queries --
    def list(self, status: str | None = None, category: str | None = None) -> list[Reminder]:
        sql = "SELECT * FROM reminders WHERE business_id = ?"
        params: list = [self.business_id]
        if status:
            sql += " AND status = ?"
            params.append(validate_choice(status, STATUSES, "Status"))
        if category:
            sql += " AND category = ?"
            params.append(category)
        sql += " ORDER BY status = 'completed', due_date, id"
        with self.db.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_row_to_reminder(r) for r in rows]

    def upcoming(self, days: int = 30, today: date | None = None, include_overdue: bool = True) -> list[Reminder]:
        """Pending reminders due within ``days`` (plus overdue ones by default)."""
        if days < 0:
            raise ValidationError("Days must be zero or positive.")
        today = today or date.today()
        end = today + timedelta(days=days)
        return [
            r for r in self.list(status="pending")
            if r.due_date <= end and (include_overdue or r.due_date >= today)
        ]

    def stats(self, today: date | None = None) -> ReminderStats:
        today = today or date.today()
        week_end = today + timedelta(days=7)
        reminders = self.list()
        pending = [r for r in reminders if not r.is_completed]
        return ReminderStats(
            total=len(reminders),
            pending=len(pending),
            completed=len(reminders) - len(pending),
            overdue=sum(1 for r in pending if r.due_date < today),
            due_this_week=sum(1 for r in pending if today <= r.due_date <= week_end),
        )
