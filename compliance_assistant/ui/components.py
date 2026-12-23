"""Small reusable UI building blocks."""

from __future__ import annotations

import html
from datetime import date, datetime

import streamlit as st

from .. import APP_NAME, __version__
from ..services.ai_service import ReplySource

_SOURCE_PILL = {
    ReplySource.AI.value: ("cv-pill-ai", "✨ AI-generated"),
    ReplySource.KNOWLEDGE_BASE.value: ("cv-pill-kb", "📘 Curated reference"),
    ReplySource.CALCULATOR.value: ("cv-pill-calc", "🧮 Exact calculation"),
    ReplySource.RATE_TABLE.value: ("cv-pill-kb", "📅 Dated rate table"),
    ReplySource.FALLBACK.value: ("cv-pill-help", "💡 Assistant help"),
}


def esc(text: object) -> str:
    return html.escape(str(text))


def page_header(title: str, subtitle: str, eyebrow: str = "") -> None:
    st.markdown(
        f"""<div class="cv-header">
        {'<div class="cv-eyebrow">' + esc(eyebrow) + '</div>' if eyebrow else ''}
        <div class="cv-title">{esc(title)}</div>
        <p class="cv-subtitle">{esc(subtitle)}</p></div>""",
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, hint: str = "", icon: str = "", accent: bool = False) -> None:
    st.markdown(
        f"""<div class="cv-card {'cv-accent' if accent else ''}">
        <div class="cv-metric-label">{esc(icon)} {esc(label)}</div>
        <div class="cv-metric-value">{esc(value)}</div>
        <div class="cv-metric-hint">{esc(hint) if hint else '&nbsp;'}</div></div>""",
        unsafe_allow_html=True,
    )


def pill(text: str, kind: str) -> str:
    return f'<span class="cv-pill cv-pill-{esc(kind)}">{esc(text)}</span>'


def source_badge(source: str | None) -> str:
    css, label = _SOURCE_PILL.get(source or "", ("cv-pill-help", "Assistant"))
    return f'<span class="cv-pill {css}">{esc(label)}</span>'


def banner(text: str, kind: str = "ok") -> None:
    st.markdown(f'<div class="cv-banner cv-banner-{esc(kind)}">{text}</div>', unsafe_allow_html=True)


def relative_due(due: date, today: date | None = None) -> str:
    days = (due - (today or date.today())).days
    if days < 0:
        return f"Overdue by {-days} day{'s' if days != -1 else ''}"
    if days == 0:
        return "Due today"
    if days == 1:
        return "Due tomorrow"
    return f"Due in {days} days"


def friendly_timestamp(value: str) -> str:
    """SQLite UTC timestamp -> '08 Dec, 14:32' (local display)."""
    try:
        dt = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value)
    from datetime import timezone

    local = dt.replace(tzinfo=timezone.utc).astimezone()
    return local.strftime("%d %b, %H:%M")


def sidebar_brand() -> None:
    """Brand logo pinned above the sidebar navigation."""
    from pathlib import Path

    assets = Path(__file__).resolve().parents[2] / "assets"
    st.logo(str(assets / "logo.svg"), size="large", icon_image=str(assets / "icon.svg"))


def due_pill(due: date, completed: bool = False, today: date | None = None) -> str:
    """Status pill coloured by urgency: red = overdue, amber = within 3 days, grey = later."""
    if completed:
        return pill("Completed", "done")
    days = (due - (today or date.today())).days
    kind = "overdue" if days < 0 else "pending" if days <= 3 else "low"
    return pill(relative_due(due, today), kind)


def sidebar_footer(ai_enabled: bool, business_name: str) -> None:
    with st.sidebar:
        st.divider()
        status = pill("● Gemini connected", "done") if ai_enabled else pill("● Offline mode", "pending")
        st.markdown(
            f"<div class='cv-row-meta'>Workspace</div><div class='cv-row-title'>{esc(business_name)}</div>"
            f"<div style='margin-top:.5rem'>{status}</div>"
            f"<div class='cv-row-meta' style='margin-top:.75rem'>v{__version__} · General guidance, not tax advice</div>",
            unsafe_allow_html=True,
        )
