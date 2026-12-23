"""ComplyVoice - AI Voice Assistant for Business Compliance.

Entry point: ``streamlit run app.py``

Sets up the page, global theme, sidebar navigation and the shared service
container, then hands off to the selected page in ``views/``.
"""

from __future__ import annotations

import streamlit as st

from compliance_assistant import APP_NAME
from compliance_assistant.ui.components import sidebar_brand, sidebar_footer
from compliance_assistant.ui.context import get_container, show_flashes
from compliance_assistant.ui.theme import inject_css

st.set_page_config(
    page_title=f"{APP_NAME} · GST Compliance Assistant",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

try:
    container = get_container()
except Exception as exc:  # the only place a fatal startup error can surface
    st.error(f"The application could not start: {exc}")
    st.info("Check the DATABASE_PATH / UPLOAD_DIR settings in your .env file and the log in logs/app.log.")
    st.stop()

sidebar_brand()

pages = {
    "Workspace": [
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/space_dashboard:", default=True),
        st.Page("views/assistant.py", title="AI Voice Assistant", icon=":material/mic:"),
    ],
    "GST Tools": [
        st.Page("views/calculator.py", title="GST Calculator", icon=":material/calculate:"),
        st.Page("views/rate_checker.py", title="Rate-Change Checker", icon=":material/history:"),
        st.Page("views/compliance_guide.py", title="Compliance Guide", icon=":material/menu_book:"),
    ],
    "Records": [
        st.Page("views/reminders.py", title="Reminders", icon=":material/event_upcoming:"),
        st.Page("views/receipts.py", title="Receipts", icon=":material/receipt_long:"),
    ],
    "Account": [
        st.Page("views/settings.py", title="Settings", icon=":material/settings:"),
    ],
}
navigation = st.navigation(pages)

try:
    business_name = container.business.get().name
except Exception:
    business_name = "My Business"
sidebar_footer(container.ai.ai_available, business_name)

show_flashes()
navigation.run()
