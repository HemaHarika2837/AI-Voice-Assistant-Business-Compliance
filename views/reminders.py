"""Reminder management: add, edit, delete, complete/reopen, upcoming view."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from compliance_assistant.exceptions import ComplianceAppError
from compliance_assistant.services.reminder_service import PRIORITIES, REMINDER_CATEGORIES, Reminder
from compliance_assistant.ui.components import due_pill, esc, metric_card, page_header, pill
from compliance_assistant.ui.context import flash, get_container

c = get_container()

page_header(
    "Reminders",
    "Track GST filing and payment tasks. You choose the due dates - confirm current deadlines on gst.gov.in.",
    eyebrow="Records",
)

stats = c.reminders.stats()
m = st.columns(4)
with m[0]:
    metric_card("Pending", str(stats.pending), "open tasks", "⏳", accent=True)
with m[1]:
    metric_card("Overdue", str(stats.overdue), "needs attention" if stats.overdue else "nothing overdue", "🚨")
with m[2]:
    metric_card("Due in 7 days", str(stats.due_this_week), "coming up", "📅")
with m[3]:
    metric_card("Completed", str(stats.completed), f"of {stats.total} total", "✅")
st.write("")


# ------------------------------------------------------------ dialogs ---
@st.dialog("Edit reminder")
def edit_dialog(reminder: Reminder) -> None:
    with st.form(f"edit_{reminder.id}", border=False):
        title = st.text_input("Title", reminder.title, max_chars=120)
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", REMINDER_CATEGORIES, index=REMINDER_CATEGORIES.index(reminder.category))
        due = c2.date_input("Due date", reminder.due_date)
        priority = c3.selectbox("Priority", PRIORITIES, index=PRIORITIES.index(reminder.priority))
        description = st.text_area("Notes", reminder.description or "", max_chars=500)
        if st.form_submit_button("Save changes", type="primary", width="stretch"):
            try:
                c.reminders.update(reminder.id, title=title, due_date=due, category=category,
                                   priority=priority, description=description)
            except ComplianceAppError as exc:
                st.error(str(exc))
            else:
                flash("Reminder updated")
                st.rerun()


@st.dialog("Delete reminder?")
def delete_dialog(reminder: Reminder) -> None:
    st.write(f"**{reminder.title}** (due {reminder.due_date:%d %b %Y}) will be permanently deleted.")
    a, b = st.columns(2)
    if a.button("Delete", type="primary", width="stretch"):
        try:
            c.reminders.delete(reminder.id)
        except ComplianceAppError as exc:
            st.error(str(exc))
        else:
            flash("Reminder deleted")
            st.rerun()
    if b.button("Cancel", width="stretch"):
        st.rerun()


def reminder_row(r: Reminder, key_prefix: str) -> None:
    with st.container(border=True):
        info, actions = st.columns([5, 3], vertical_alignment="center")
        status = due_pill(r.due_date, r.is_completed)
        info.markdown(
            f"<div class='cv-row-title'>{esc(r.title)}</div>"
            f"<div class='cv-row-meta'>{r.due_date:%a, %d %b %Y} · {esc(r.category)}</div>"
            f"<div style='margin-top:.35rem'>{status} {pill(r.priority + ' priority', r.priority.lower())}</div>"
            + (f"<div class='cv-row-meta' style='margin-top:.35rem'>{esc(r.description)}</div>" if r.description else ""),
            unsafe_allow_html=True,
        )
        b1, b2, b3 = actions.columns(3)
        if r.is_completed:
            if b1.button("Reopen", key=f"{key_prefix}_open_{r.id}", icon=":material/undo:", width="stretch"):
                c.reminders.mark_pending(r.id)
                flash("Reminder reopened", "info")
                st.rerun()
        elif b1.button("Done", key=f"{key_prefix}_done_{r.id}", icon=":material/check:", type="primary", width="stretch"):
            c.reminders.mark_completed(r.id)
            flash("Marked as completed")
            st.rerun()
        if b2.button("Edit", key=f"{key_prefix}_edit_{r.id}", icon=":material/edit:", width="stretch"):
            edit_dialog(r)
        if b3.button("Delete", key=f"{key_prefix}_del_{r.id}", icon=":material/delete:", width="stretch"):
            delete_dialog(r)


upcoming_tab, all_tab, add_tab = st.tabs(["Upcoming", "All reminders", "➕ Add reminder"])

with upcoming_tab:
    window = st.segmented_control("Window", [7, 30, 90], default=30, format_func=lambda d: f"Next {d} days",
                                  key="rem_window") or 30
    upcoming = c.reminders.upcoming(int(window))
    if not upcoming:
        st.info("No pending reminders in this window. Add one from the **Add reminder** tab.")
    for r in upcoming:
        reminder_row(r, "up")

with all_tab:
    f1, f2 = st.columns(2)
    status_filter = f1.selectbox("Status", ["All", "Pending", "Completed"])
    cat_filter = f2.selectbox("Category", ["All"] + list(REMINDER_CATEGORIES))
    reminders = c.reminders.list(
        status=None if status_filter == "All" else status_filter.lower(),
        category=None if cat_filter == "All" else cat_filter,
    )
    st.caption(f"{len(reminders)} reminder(s)")
    for r in reminders:
        reminder_row(r, "all")
    if reminders:
        export = pd.DataFrame(
            [{"Title": r.title, "Category": r.category, "Due date": r.due_date.isoformat(), "Priority": r.priority,
              "Status": r.status, "Notes": r.description or ""} for r in reminders]
        )
        st.download_button("Export reminders (CSV)", export.to_csv(index=False).encode("utf-8"),
                           file_name="reminders.csv", mime="text/csv")

with add_tab:
    st.caption("Tip: pick a category, then enter the due date shown on the GST portal for your filing period.")
    with st.form("add_reminder", clear_on_submit=True):
        title = st.text_input("Title *", placeholder="e.g. File GSTR-3B for November", max_chars=120)
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", REMINDER_CATEGORIES)
        due = c2.date_input("Due date *", date.today() + timedelta(days=7))
        priority = c3.selectbox("Priority", PRIORITIES, index=1)
        description = st.text_area("Notes", placeholder="Optional details, documents to prepare…", max_chars=500)
        if st.form_submit_button("Add reminder", type="primary"):
            try:
                created = c.reminders.create(title, due, category, priority, description)
            except ComplianceAppError as exc:
                st.error(str(exc))
            else:
                flash(f"Reminder added: {created.title}")
                st.rerun()
