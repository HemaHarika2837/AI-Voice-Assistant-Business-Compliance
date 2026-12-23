"""End-to-end UI smoke tests using Streamlit's headless AppTest runner.

Each page is rendered against a temporary database in offline AI mode, and key
interactions (calculator, adding a reminder, chatting) are exercised.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from compliance_assistant.config import get_settings
from compliance_assistant.services.gst_calculator import TransactionType
from compliance_assistant.ui.context import get_container

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["views/dashboard.py", "views/assistant.py", "views/calculator.py", "views/compliance_guide.py",
         "views/reminders.py", "views/receipts.py", "views/settings.py", "views/rate_checker.py"]


@pytest.fixture
def ui_env(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("GEMINI_API_KEY", "")  # force offline mode even if a real .env exists
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "ui.db"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    get_settings.cache_clear()
    st.cache_resource.clear()
    yield tmp_path
    get_settings.cache_clear()
    st.cache_resource.clear()


def _app() -> AppTest:
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_without_errors(ui_env, page):
    at = _app()
    at.run()
    at.switch_page(page)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_dashboard_shows_offline_badge(ui_env):
    at = _app()
    at.run()
    html = " ".join(m.value for m in at.markdown)
    assert "Compliance overview" in html
    assert "Offline mode" in html


def test_calculator_page_computes_inter_state(ui_env):
    at = _app()
    at.run()
    at.switch_page("views/calculator.py").run()
    at.number_input[0].set_value(50000).run()
    at.radio[0].set_value(TransactionType.INTER_STATE).run()
    html = " ".join(m.value for m in at.markdown)
    assert "IGST @ 18%" in html and "₹9,000.00" in html and "₹59,000.00" in html


def test_add_reminder_through_form_persists(ui_env):
    at = _app()
    at.run()
    at.switch_page("views/reminders.py").run()
    title_input = next(t for t in at.text_input if t.label.startswith("Title"))
    title_input.input("File GSTR-3B for June")
    submit = next(b for b in at.button if b.label == "Add reminder")
    submit.click().run()
    assert not at.exception
    titles = [r.title for r in get_container().reminders.list()]
    assert "File GSTR-3B for June" in titles


def test_chat_text_question_gets_labelled_answer(ui_env):
    at = _app()
    at.run()
    at.switch_page("views/assistant.py").run()
    at.toggle[0].set_value(False).run()  # don't call TTS in tests
    at.chat_input[0].set_value("Calculate 18% GST on 10000").run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Exact calculation" in text and "11,800.00" in text
    at.chat_input[0].set_value("What is reverse charge?").run()
    text = " ".join(m.value for m in at.markdown)
    assert "Curated reference" in text and "Reverse Charge" in text


def test_rate_checker_applies_section_14(ui_env):
    at = _app()
    at.run()
    at.switch_page("views/rate_checker.py").run()
    text = " ".join(m.value for m in at.markdown)
    assert "14(a)(i)" in text and "₹500.00" in text and "₹1,300.00" in text
    at.date_input(key="rc_payment").set_value(date(2025, 9, 19)).run()
    text = " ".join(m.value for m in at.markdown)
    assert "14(a)(iii)" in text and "₹1,800.00" in text
    assert not at.exception
