"""Dashboard: KPIs, expense charts, upcoming reminders, recent activity, shortcuts."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from compliance_assistant.services.gst_calculator import TransactionType, calculate_gst, format_inr
from compliance_assistant.ui.components import (
    due_pill,
    esc,
    friendly_timestamp,
    metric_card,
    page_header,
    pill,
)
from compliance_assistant.ui.context import get_container
from compliance_assistant.ui.theme import PRIMARY, plotly_layout

c = get_container()
business = c.business.get()

page_header(
    "Compliance overview",
    f"{business.name} · {business.filing_frequency} filer"
    + (f" · GSTIN {business.gstin}" if business.gstin else " · add your GSTIN in Settings"),
    eyebrow="Dashboard",
)

totals = c.receipts.totals()
stats = c.reminders.stats()

k1, k2, k3, k4 = st.columns(4)
with k1:
    metric_card("Total receipts", f"{totals['count']}", "stored securely on this device", "🧾", accent=True)
with k2:
    metric_card("Recorded expenses", f"₹{format_inr(totals['amount'])}", f"incl. ₹{format_inr(totals['gst'])} GST paid", "💳")
with k3:
    hint = f"{stats.overdue} overdue · {stats.due_this_week} due this week" if stats.pending else "you're all caught up"
    metric_card("Pending reminders", f"{stats.pending}", hint, "⏰")
with k4:
    rate = f"{stats.completed / stats.total:.0%} completion rate" if stats.total else "no reminders yet"
    metric_card("Completed reminders", f"{stats.completed}", rate, "✅")

st.write("")

# ---------------------------------------------------------------- charts ---
left, right = st.columns([3, 2], gap="medium")
with left:
    with st.container(border=True):
        st.markdown("**Monthly expenses** · last 6 months")
        monthly = c.receipts.monthly_summary(6)
        if monthly["Amount"].sum() == 0:
            st.caption("Upload receipts to see your monthly spending trend.")
        fig = go.Figure(
            go.Bar(
                x=monthly["Month"], y=monthly["Amount"], marker=dict(color=PRIMARY, cornerradius=4),
                hovertemplate="<b>%{x}</b><br>₹%{y:,.2f}<extra></extra>",
            )
        )
        fig.update_layout(**plotly_layout(yaxis=dict(gridcolor="#EEF2F6", tickprefix="₹", zeroline=False)))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

with right:
    with st.container(border=True):
        st.markdown("**Spend by category**")
        by_cat = c.receipts.category_summary()
        if by_cat.empty:
            st.caption("No receipts yet.")
            st.page_link("views/receipts.py", label="Upload your first receipt", icon=":material/upload:")
        else:
            top = by_cat.head(6).iloc[::-1]
            fig = go.Figure(
                go.Bar(
                    x=top["Amount"], y=top["Category"], orientation="h",
                    marker=dict(color=PRIMARY, cornerradius=4),
                    customdata=top["Count"],
                    hovertemplate="<b>%{y}</b><br>₹%{x:,.2f} · %{customdata} receipt(s)<extra></extra>",
                )
            )
            fig.update_layout(**plotly_layout(
                xaxis=dict(gridcolor="#EEF2F6", tickprefix="₹", zeroline=False),
                yaxis=dict(showgrid=False, tickfont=dict(color="#334155")),
            ))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

# ------------------------------------------------- reminders + activity ---
left, right = st.columns([3, 2], gap="medium")
with left:
    with st.container(border=True):
        head, link = st.columns([3, 1])
        head.markdown("**Upcoming deadlines** · next 30 days")
        with link:
            st.page_link("views/reminders.py", label="View all", icon=":material/arrow_forward:")
        upcoming = c.reminders.upcoming(30)[:6]
        if not upcoming:
            st.caption("No pending reminders in the next 30 days.")
        for r in upcoming:
            st.markdown(
                f"<div class='cv-activity'><span class='cv-row-title'>{esc(r.title)}</span> "
                f"{pill(r.category, 'low')}<br><span class='cv-row-meta'>{r.due_date:%a, %d %b %Y}</span> "
                f"{due_pill(r.due_date)}</div>",
                unsafe_allow_html=True,
            )

with right:
    with st.container(border=True):
        st.markdown("**Recent activity**")
        activities = c.activity.recent(7)
        if not activities:
            st.caption("Your actions will appear here.")
        icons = {"receipt": "🧾", "reminder": "⏰", "business profile": "🏢"}
        for a in activities:
            st.markdown(
                f"<div class='cv-activity'>{icons.get(a.entity_type, '•')} <b>{esc(a.action)}</b> {esc(a.entity_type)}"
                f"{' · ' + esc(a.details) if a.details else ''}"
                f"<div class='cv-activity-time'>{friendly_timestamp(a.created_at)}</div></div>",
                unsafe_allow_html=True,
            )

# -------------------------------------------------------------- shortcuts ---
left, right = st.columns(2, gap="medium")
with left:
    with st.container(border=True):
        st.markdown("**🧮 Quick GST calculator**")
        a, b, t = st.columns([2, 1, 2])
        amount = a.number_input("Amount (₹)", min_value=0.0, value=10000.0, step=500.0, key="dash_amt")
        rate = b.selectbox("Rate %", [0, 3, 5, 12, 18, 28, 40], index=4, key="dash_rate")
        txn = t.selectbox("Supply", list(TransactionType), format_func=lambda x: x.label, key="dash_txn")
        result = calculate_gst(amount, rate, txn)
        if txn is TransactionType.INTRA_STATE:
            st.markdown(
                f"CGST **₹{format_inr(result.cgst)}** + SGST **₹{format_inr(result.sgst)}** → "
                f"Invoice total **₹{format_inr(result.invoice_total)}**"
            )
        else:
            st.markdown(f"IGST **₹{format_inr(result.igst)}** → Invoice total **₹{format_inr(result.invoice_total)}**")
        st.page_link("views/calculator.py", label="Open full calculator", icon=":material/calculate:")

with right:
    with st.container(border=True):
        st.markdown("**🎙️ Ask the assistant**")
        with st.form("dash_ask", clear_on_submit=True, border=False):
            question = st.text_input(
                "Your question", placeholder="e.g. What is the difference between CGST and IGST?",
                label_visibility="collapsed",
            )
            if st.form_submit_button("Ask", type="primary", width="stretch") and question.strip():
                st.session_state["pending_question"] = question.strip()
                st.switch_page("views/assistant.py")
        st.page_link("views/assistant.py", label="Open voice assistant", icon=":material/mic:")
