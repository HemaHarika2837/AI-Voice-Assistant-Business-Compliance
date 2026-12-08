import sqlite3

import pytest

from compliance_assistant.database import SCHEMA_VERSION, Database
from compliance_assistant.exceptions import NotFoundError, StorageError, ValidationError


def test_initialize_creates_all_tables(tmp_path):
    db = Database(tmp_path / "nested" / "app.db")
    business_id = db.initialize()
    assert business_id == 1
    assert db.schema_version() == SCHEMA_VERSION
    counts = db.table_counts()
    assert set(counts) == {"businesses", "receipts", "reminders", "conversations", "activity_log"}
    assert counts["businesses"] == 1


def test_initialize_is_idempotent(tmp_path):
    db = Database(tmp_path / "app.db")
    assert db.initialize() == db.initialize() == 1
    assert db.table_counts()["businesses"] == 1


def test_data_persists_across_restarts(settings):
    from compliance_assistant.container import build_container
    from compliance_assistant.services.ai_service import AIService

    first = build_container(settings, ai=AIService())
    first.reminders.create("Persisted reminder", "2030-01-01", "GSTR-1")
    second = build_container(settings, ai=AIService())  # simulates an app restart
    assert [r.title for r in second.reminders.list()] == ["Persisted reminder"]


def test_check_constraints_are_enforced(tmp_path):
    db = Database(tmp_path / "app.db")
    db.initialize()
    with pytest.raises(StorageError):
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO reminders (business_id, title, due_date, status) VALUES (1, 'x', '2030-01-01', 'bogus')"
            )


def test_foreign_keys_are_enforced(tmp_path):
    db = Database(tmp_path / "app.db")
    db.initialize()
    with pytest.raises(StorageError):
        with db.connect() as conn:
            conn.execute("INSERT INTO reminders (business_id, title, due_date) VALUES (999, 'x', '2030-01-01')")


def test_transaction_rolls_back_on_error(tmp_path):
    db = Database(tmp_path / "app.db")
    db.initialize()
    with pytest.raises(RuntimeError):
        with db.connect() as conn:
            conn.execute("INSERT INTO reminders (business_id, title, due_date) VALUES (1, 'temp', '2030-01-01')")
            raise RuntimeError("boom")
    assert db.table_counts()["reminders"] == 0


def test_money_is_stored_as_integer_paise(app):
    app.receipts.add(vendor_name="V", receipt_date="2025-01-01", amount="1234.56", category="Rent")
    raw = sqlite3.connect(app.settings.database_path).execute("SELECT amount_paise FROM receipts").fetchone()[0]
    assert raw == 123456 and isinstance(raw, int)


def test_business_profile_update_and_validation(app):
    updated = app.business.update(name="Sharma Traders", gstin="27AAPFU0939F1ZV", filing_frequency="Quarterly (QRMP)")
    assert updated.name == "Sharma Traders"
    assert updated.state == "Maharashtra"  # derived from GSTIN state code
    with pytest.raises(ValidationError):
        app.business.update(name="X", gstin="27AAPFU0939F1ZV", state="Karnataka")
    with pytest.raises(ValidationError):
        app.business.update(name="", gstin=None)


def test_conversation_history_round_trip(app):
    convo = app.conversations
    sid = convo.new_session_id()
    convo.add_message(sid, "user", "What is GST?", input_mode="voice")
    convo.add_message(sid, "assistant", "GST is ...", source="knowledge_base")
    history = convo.history(sid)
    assert [(m.role, m.input_mode) for m in history] == [("user", "voice"), ("assistant", "text")]
    assert convo.latest_session_id() == sid
    assert convo.sessions()[0]["title"] == "What is GST?"
    assert convo.clear_session(sid) == 2
    assert convo.history(sid) == []


def test_conversation_rejects_invalid_messages(app):
    with pytest.raises(ValidationError):
        app.conversations.add_message("s1", "system", "hi")
    with pytest.raises(ValidationError):
        app.conversations.add_message("s1", "user", "   ")


def test_activity_log_records_actions(app):
    app.reminders.create("Track me", "2030-01-01")
    latest = app.activity.recent(1)[0]
    assert (latest.action, latest.entity_type) == ("Added", "reminder")


def test_missing_records_raise_not_found(app):
    with pytest.raises(NotFoundError):
        app.reminders.get(12345)
    with pytest.raises(NotFoundError):
        app.receipts.get(12345)
