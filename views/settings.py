"""Settings: business profile, AI configuration status, data management."""

from __future__ import annotations

import streamlit as st

from compliance_assistant import __version__
from compliance_assistant.exceptions import ComplianceAppError
from compliance_assistant.services.business_service import BUSINESS_TYPES, FILING_FREQUENCIES
from compliance_assistant.ui.components import banner, esc, page_header
from compliance_assistant.ui.context import flash, get_container
from compliance_assistant.validators import INDIAN_STATES

c = get_container()
business = c.business.get()

page_header("Settings", "Business profile, AI configuration and data management.", eyebrow="Account")

profile_tab, ai_tab, data_tab = st.tabs(["Business profile", "AI & voice", "Data"])

with profile_tab:
    with st.form("profile"):
        name = st.text_input("Business name *", business.name, max_chars=120)
        c1, c2 = st.columns(2)
        gstin = c1.text_input("GSTIN", business.gstin or "", max_chars=15, placeholder="e.g. 27AAPFU0939F1ZV",
                              help="Validated for format, state code and check character.")
        state_options = [""] + INDIAN_STATES
        state = c2.selectbox("State", state_options,
                             index=state_options.index(business.state) if business.state in state_options else 0,
                             format_func=lambda s: s or "Select state…")
        c3, c4 = st.columns(2)
        type_options = [""] + list(BUSINESS_TYPES)
        btype = c3.selectbox("Business type", type_options,
                             index=type_options.index(business.business_type) if business.business_type in type_options else 0,
                             format_func=lambda s: s or "Select…")
        freq = c4.selectbox("GST filing frequency", FILING_FREQUENCIES,
                            index=FILING_FREQUENCIES.index(business.filing_frequency))
        email = st.text_input("Contact email", business.email or "", max_chars=254)
        if st.form_submit_button("Save profile", type="primary"):
            try:
                c.business.update(name=name, gstin=gstin, state=state or None, business_type=btype or None,
                                  filing_frequency=freq, email=email)
            except ComplianceAppError as exc:
                st.error(str(exc))
            else:
                flash("Business profile saved")
                st.rerun()

with ai_tab:
    if c.ai.ai_available:
        banner(f"✨ Gemini is configured (model <code>{esc(c.ai.model_name)}</code>). The key is loaded from <code>.env</code> and never displayed.", "ok")
        if st.button("Test AI connection", icon=":material/network_check:"):
            with st.spinner("Contacting Gemini…"):
                ok, message = c.ai.test_connection()
            (st.success if ok else st.error)(message)
    else:
        banner("📘 Running in <b>offline mode</b>: no <code>GEMINI_API_KEY</code> found. Calculator, reminders, receipts "
               "and curated answers all work without it.", "warn")
    st.markdown(
        """
**Enable AI answers**
1. Create a free key at [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Copy `.env.example` to `.env` in the project folder.
3. Set `GEMINI_API_KEY=your-key` (optionally `GEMINI_MODEL`).
4. Restart the app (`Ctrl+C`, then `streamlit run app.py`).

**Voice**
- *Speech-to-text:* browser microphone → Google Web Speech API (internet required), language `"""
        + esc(c.settings.speech_language)
        + """`.
- *Text-to-speech:* gTTS (Indian-English voice); falls back to your browser's built-in voice when offline.
"""
    )

with data_tab:
    counts = c.db.table_counts()
    st.markdown("**Database**")
    st.code(str(c.settings.database_path), language=None)
    cols = st.columns(len(counts))
    for col, (table, n) in zip(cols, counts.items()):
        col.metric(table.replace("_", " ").title(), n)
    st.markdown("**Storage**")
    st.caption(f"Receipt files: `{c.settings.upload_dir}` · Logs: `{c.settings.log_dir / 'app.log'}` · "
               f"Max upload {c.settings.max_upload_mb} MB · App v{__version__}")
    st.divider()
    st.markdown("**Clear chat history**")
    confirm = st.checkbox("I understand all conversations will be deleted permanently")
    if st.button("Delete all conversations", disabled=not confirm, icon=":material/delete_forever:"):
        n = c.conversations.clear_all()
        st.session_state.pop("chat_session_id", None)
        flash(f"Deleted {n} message(s)")
        st.rerun()
