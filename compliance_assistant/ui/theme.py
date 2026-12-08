"""Design tokens and global CSS for a clean SaaS look."""

from __future__ import annotations

import streamlit as st

# Design tokens (kept in one place so charts and CSS agree)
PRIMARY = "#4F46E5"      # indigo-600
PRIMARY_SOFT = "#EEF2FF"  # indigo-50
INK = "#0F172A"          # slate-900
MUTED = "#64748B"        # slate-500
BORDER = "#E2E8F0"       # slate-200
SURFACE = "#FFFFFF"
CANVAS = "#F8FAFC"       # slate-50
SUCCESS = "#059669"
WARNING = "#D97706"
DANGER = "#DC2626"
CHART_GRID = "#EEF2F6"

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"], .stMarkdown, .stTextInput, .stButton, .stSelectbox {{
    font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
.block-container {{ padding-top: 2rem; padding-bottom: 4rem; max-width: 1240px; }}
h1, h2, h3, h4 {{ color: {INK}; letter-spacing: -0.01em; }}

/* Sidebar */
section[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
.cv-brand {{ display:flex; align-items:center; gap:.6rem; padding:.25rem 0 1rem 0; }}
.cv-brand-logo {{ width:36px; height:36px; border-radius:10px; background:linear-gradient(135deg,{PRIMARY},#7C3AED);
    display:flex; align-items:center; justify-content:center; color:#fff; font-weight:700; font-size:18px; }}
.cv-brand-name {{ font-weight:700; font-size:1.05rem; color:{INK}; line-height:1.1; }}
.cv-brand-sub {{ font-size:.72rem; color:{MUTED}; }}

/* Page header */
.cv-header {{ margin-bottom: 1.25rem; }}
.cv-eyebrow {{ font-size:.75rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:{PRIMARY}; }}
.cv-title {{ font-size:1.75rem; font-weight:700; color:{INK}; margin:.15rem 0 .25rem 0; }}
.cv-subtitle {{ color:{MUTED}; font-size:.95rem; margin:0; }}

/* Metric cards */
.cv-card {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:14px; padding:1.05rem 1.15rem;
    box-shadow:0 1px 2px rgba(15,23,42,.04); height:100%; }}
.cv-metric-label {{ font-size:.8rem; color:{MUTED}; font-weight:500; display:flex; align-items:center; gap:.4rem; }}
.cv-metric-value {{ font-size:clamp(1rem, 1.55vw, 1.6rem); font-weight:700; color:{INK}; margin-top:.3rem;
    font-variant-numeric: tabular-nums; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.cv-metric-hint {{ font-size:.78rem; color:{MUTED}; margin-top:.15rem; }}
.cv-accent {{ border-top:3px solid {PRIMARY}; }}

/* Pills / badges */
.cv-pill {{ display:inline-flex; align-items:center; gap:.3rem; padding:.12rem .55rem; border-radius:999px;
    font-size:.72rem; font-weight:600; border:1px solid transparent; white-space:nowrap; }}
.cv-pill-ai {{ background:#F5F3FF; color:#6D28D9; border-color:#DDD6FE; }}
.cv-pill-kb {{ background:#ECFDF5; color:#047857; border-color:#A7F3D0; }}
.cv-pill-calc {{ background:{PRIMARY_SOFT}; color:#4338CA; border-color:#C7D2FE; }}
.cv-pill-help {{ background:#F1F5F9; color:#475569; border-color:{BORDER}; }}
.cv-pill-pending {{ background:#FFFBEB; color:#B45309; border-color:#FDE68A; }}
.cv-pill-done {{ background:#ECFDF5; color:#047857; border-color:#A7F3D0; }}
.cv-pill-overdue {{ background:#FEF2F2; color:#B91C1C; border-color:#FECACA; }}
.cv-pill-high {{ background:#FEF2F2; color:#B91C1C; border-color:#FECACA; }}
.cv-pill-medium {{ background:#FFFBEB; color:#B45309; border-color:#FDE68A; }}
.cv-pill-low {{ background:#F1F5F9; color:#475569; border-color:{BORDER}; }}

/* List rows */
.cv-row-title {{ font-weight:600; color:{INK}; }}
.cv-row-meta {{ font-size:.8rem; color:{MUTED}; }}
.cv-activity {{ padding:.55rem 0; border-bottom:1px solid {BORDER}; font-size:.88rem; }}
.cv-activity:last-child {{ border-bottom:none; }}
.cv-activity-time {{ color:{MUTED}; font-size:.75rem; }}

/* Status banner */
.cv-banner {{ border-radius:12px; padding:.7rem 1rem; font-size:.88rem; border:1px solid {BORDER}; background:{SURFACE}; }}
.cv-banner-ok {{ background:#ECFDF5; border-color:#A7F3D0; color:#065F46; }}
.cv-banner-warn {{ background:#FFFBEB; border-color:#FDE68A; color:#92400E; }}

/* Streamlit widgets */
div[data-testid="stForm"] {{ border:1px solid {BORDER}; border-radius:14px; background:{SURFACE}; padding:1.25rem; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:14px; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ border-radius:10px; font-weight:500; }}
div[data-testid="stChatMessage"] {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:14px; padding:.75rem 1rem; }}
div[data-testid="stMetric"] {{ background:{SURFACE}; border:1px solid {BORDER}; border-radius:14px; padding:.8rem 1rem; }}
.stTabs [data-baseweb="tab-list"] {{ gap:.25rem; }}
#MainMenu, footer {{ visibility:hidden; }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def plotly_layout(**overrides) -> dict:
    """Shared Plotly layout: recessive grid, no chart junk, Inter font."""
    layout = dict(
        font=dict(family="Inter, system-ui, sans-serif", size=12, color=MUTED),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8),
        height=300,
        showlegend=False,
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=BORDER, font=dict(color=INK, family="Inter")),
        xaxis=dict(showgrid=False, zeroline=False, linecolor=BORDER, tickfont=dict(color=MUTED)),
        yaxis=dict(gridcolor=CHART_GRID, zeroline=False, tickfont=dict(color=MUTED)),
        bargap=0.35,
    )
    layout.update(overrides)
    for axis in ("xaxis", "yaxis"):  # let Plotly grow margins so tick labels are never clipped
        layout[axis] = {**layout[axis], "automargin": True}
    return layout
