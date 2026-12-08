from datetime import date, timedelta

import pytest

from compliance_assistant.exceptions import NotFoundError, ValidationError

TODAY = date(2026, 6, 15)


def test_create_and_get(app):
    r = app.reminders.create("File GSTR-1", "2026-07-11", "GSTR-1", "High", "  June sales  ")
    fetched = app.reminders.get(r.id)
    assert fetched.title == "File GSTR-1"
    assert fetched.due_date == date(2026, 7, 11)
    assert fetched.status == "pending"
    assert fetched.description == "June sales"


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(title="", due_date="2026-07-01"),
        dict(title="x", due_date="not-a-date"),
        dict(title="x", due_date="2026-07-01", category="Invented"),
        dict(title="x", due_date="2026-07-01", priority="Urgent"),
        dict(title="x" * 121, due_date="2026-07-01"),
    ],
)
def test_create_validation(app, kwargs):
    with pytest.raises(ValidationError):
        app.reminders.create(**kwargs)


def test_update_changes_fields(app):
    r = app.reminders.create("Old", "2026-07-01")
    updated = app.reminders.update(r.id, title="New title", due_date=date(2026, 8, 20),
                                   category="GSTR-3B", priority="Low", description="moved")
    assert (updated.title, updated.due_date, updated.category, updated.priority, updated.description) == (
        "New title", date(2026, 8, 20), "GSTR-3B", "Low", "moved")


def test_update_missing_reminder(app):
    with pytest.raises(NotFoundError):
        app.reminders.update(999, title="x", due_date="2026-01-01", category="Other", priority="Low")


def test_complete_and_reopen(app):
    r = app.reminders.create("Pay GST", "2026-07-20", "GST Payment")
    done = app.reminders.mark_completed(r.id)
    assert done.is_completed and done.completed_at is not None
    reopened = app.reminders.mark_pending(r.id)
    assert reopened.status == "pending" and reopened.completed_at is None


def test_delete(app):
    r = app.reminders.create("Temp", "2026-07-20")
    app.reminders.delete(r.id)
    with pytest.raises(NotFoundError):
        app.reminders.get(r.id)


def test_upcoming_overdue_and_stats(app):
    rem = app.reminders
    overdue = rem.create("Overdue", TODAY - timedelta(days=2))
    soon = rem.create("Soon", TODAY + timedelta(days=3))
    later = rem.create("Later", TODAY + timedelta(days=45))
    finished = rem.create("Finished", TODAY + timedelta(days=1))
    rem.mark_completed(finished.id)

    upcoming_ids = [r.id for r in rem.upcoming(30, today=TODAY)]
    assert upcoming_ids == [overdue.id, soon.id]  # sorted by due date, completed excluded
    assert [r.id for r in rem.upcoming(30, today=TODAY, include_overdue=False)] == [soon.id]
    assert later.id in [r.id for r in rem.upcoming(60, today=TODAY)]

    stats = rem.stats(today=TODAY)
    assert (stats.total, stats.pending, stats.completed, stats.overdue, stats.due_this_week) == (4, 3, 1, 1, 1)
    assert rem.get(overdue.id).is_overdue(TODAY)
    assert rem.get(soon.id).days_until_due(TODAY) == 3


def test_list_filters(app):
    a = app.reminders.create("A", "2026-07-01", "GSTR-1")
    app.reminders.create("B", "2026-07-02", "GSTR-3B")
    app.reminders.mark_completed(a.id)
    assert [r.title for r in app.reminders.list(status="pending")] == ["B"]
    assert [r.title for r in app.reminders.list(category="GSTR-1")] == ["A"]
    with pytest.raises(ValidationError):
        app.reminders.list(status="archived")
