"""Streamlit-side access to the application container (created once per process)."""

from __future__ import annotations

import streamlit as st

from ..config import get_settings
from ..container import AppContainer, build_container


@st.cache_resource(show_spinner="Starting ComplyVoice…")
def get_container() -> AppContainer:
    return build_container(get_settings())


def flash(message: str, kind: str = "success") -> None:
    """Queue a toast to show after the next rerun (survives st.rerun())."""
    st.session_state.setdefault("_flash", []).append((message, kind))


def show_flashes() -> None:
    icons = {"success": "✅", "error": "⚠️", "info": "ℹ️"}
    for message, kind in st.session_state.pop("_flash", []):
        st.toast(message, icon=icons.get(kind, "ℹ️"))
