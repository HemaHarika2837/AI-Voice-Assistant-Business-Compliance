"""Compliance guide: browse the curated GST reference by topic."""

from __future__ import annotations

import streamlit as st

from compliance_assistant.services import gst_knowledge as kb
from compliance_assistant.ui.components import page_header

page_header(
    "Compliance Guide",
    "Hand-curated GST notes for small businesses - the same reference the assistant uses offline.",
    eyebrow="GST Tools",
)

st.info(f"**{kb.DISCLAIMER}**  \nContent last reviewed: {kb.CONTENT_REVIEWED_ON}.", icon="ℹ️")

query = st.text_input("Search topics", placeholder="e.g. invoice, reverse charge, GSTR-1, registration")
selected = st.pills("Category", ["All"] + kb.categories(), default="All", key="guide_cat")

if query.strip():
    entries = [e for e, _ in kb.search(query, limit=8, min_score=0.5)]
    st.caption(f"{len(entries)} matching topic(s)")
else:
    entries = list(kb.KNOWLEDGE_BASE)
if selected and selected != "All":
    entries = [e for e in entries if e.category == selected]

if not entries:
    st.warning("No topics matched. Try different words, or ask the AI assistant.")

for entry in entries:
    with st.expander(f"**{entry.title}** · {entry.category}"):
        st.markdown(entry.content)
        cols = st.columns([3, 1])
        cols[0].caption(f"Confirm on the official source: {entry.source}")
        if cols[1].button("Ask assistant", key=f"ask_{entry.id}", icon=":material/mic:", width="stretch"):
            st.session_state["pending_question"] = f"Explain {entry.title.rstrip('?')} in simple terms."
            st.switch_page("views/assistant.py")

st.divider()
st.markdown("**Official resources**")
for name, url in kb.OFFICIAL_SOURCES.items():
    st.markdown(f"- [{name}]({url})")
