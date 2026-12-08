"""AI routing and fallback behaviour - no network calls (Gemini is faked)."""

from decimal import Decimal

import pytest

from compliance_assistant.config import load_settings
from compliance_assistant.exceptions import AIServiceError
from compliance_assistant.services import gst_knowledge as kb
from compliance_assistant.services.ai_service import AIService, ReplySource, _friendly_ai_error


class FakeGenerator:
    def __init__(self, reply="AI says hello", error: Exception | None = None):
        self.reply, self.error, self.calls = reply, error, []

    def generate(self, system_prompt, history, question):
        self.calls.append((system_prompt, list(history), question))
        if self.error:
            raise self.error
        return self.reply


def test_offline_mode_answers_from_curated_reference():
    service = AIService()
    assert not service.ai_available
    reply = service.ask("What is the difference between CGST and IGST?")
    assert reply.source is ReplySource.KNOWLEDGE_BASE
    assert "IGST" in reply.content
    assert reply.references == ["CGST vs SGST vs IGST"]
    assert reply.notice is None


def test_calculations_never_go_to_the_model():
    fake = FakeGenerator()
    reply = AIService(fake, "fake").ask("Calculate 18% GST on 10000")
    assert reply.source is ReplySource.CALCULATOR
    assert reply.calculation.total_gst == Decimal("1800.00")
    assert "11,800.00" in reply.content
    assert fake.calls == []


def test_ai_answer_is_grounded_and_labelled():
    fake = FakeGenerator("Here is an explanation.")
    history = [("user", "hi"), ("assistant", "hello"), ("system", "ignored")]
    reply = AIService(fake, "fake").ask("Explain reverse charge", history)
    assert reply.source is ReplySource.AI
    assert reply.content == "Here is an explanation."
    system_prompt, sent_history, question = fake.calls[0]
    assert "Reverse Charge Mechanism" in system_prompt  # curated notes injected as context
    assert sent_history == [("user", "hi"), ("assistant", "hello")]  # unknown roles dropped
    assert question == "Explain reverse charge"


def test_falls_back_to_reference_when_ai_fails():
    fake = FakeGenerator(error=AIServiceError("The Gemini API quota or rate limit was reached."))
    reply = AIService(fake, "fake").ask("What must a tax invoice contain?")
    assert reply.source is ReplySource.KNOWLEDGE_BASE
    assert "quota" in reply.notice
    assert "Rule 46" in reply.content


def test_unexpected_exception_is_contained():
    reply = AIService(FakeGenerator(error=KeyError("x")), "fake").ask("Who needs GST registration?")
    assert reply.source is ReplySource.KNOWLEDGE_BASE
    assert "KeyError" in reply.notice


def test_unknown_question_offline_gives_help():
    reply = AIService().ask("Tell me a joke about cats")
    assert reply.source is ReplySource.FALLBACK
    assert "GEMINI_API_KEY" in reply.content


def test_empty_question():
    assert AIService().ask("   ").source is ReplySource.FALLBACK


def test_test_connection_paths():
    assert AIService().test_connection()[0] is False
    assert AIService(FakeGenerator("OK"), "m").test_connection()[0] is True
    assert AIService(FakeGenerator(error=AIServiceError("bad key")), "m").test_connection() == (False, "bad key")


@pytest.mark.parametrize("raw,expected", [("401 API key not valid", "rejected"), ("429 RESOURCE_EXHAUSTED", "quota"),
                                          ("404 model not found", "not found"), ("Connection timed out", "network"),
                                          ("weird", "temporarily unavailable")])
def test_friendly_error_messages(raw, expected):
    assert expected in _friendly_ai_error(Exception(raw))


def test_settings_treat_missing_or_placeholder_key_as_offline(monkeypatch, tmp_path):
    empty_env = tmp_path / ".env"
    empty_env.write_text("")
    monkeypatch.setenv("GEMINI_API_KEY", "your_api_key_here")
    settings = load_settings(empty_env)
    assert settings.ai_enabled is False
    assert AIService.from_settings(settings).ai_available is False
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert load_settings(empty_env).ai_enabled is False


def test_settings_repr_never_leaks_key(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSySECRETSECRET")
    settings = load_settings(tmp_path / "missing.env")
    assert settings.ai_enabled
    assert "SECRET" not in repr(settings)


@pytest.mark.parametrize("question,expected_id", [
    ("Who needs to register for GST?", "registration_threshold"),
    ("When is GSTR-3B due?", "filing_due_dates"),
    ("what should a tax invoice contain", "invoice_requirements"),
    ("explain input tax credit", "input_tax_credit"),
    ("can you file my return for me", "assistant_scope"),
    ("What is the QRMP scheme?", "qrmp_scheme"),
])
def test_knowledge_search_ranking(question, expected_id):
    assert kb.best_match(question).id == expected_id


def test_knowledge_entries_are_well_formed():
    ids = [e.id for e in kb.KNOWLEDGE_BASE]
    assert len(ids) == len(set(ids))
    for entry in kb.KNOWLEDGE_BASE:
        assert entry.title and entry.content and entry.keywords
        assert entry.source.startswith("https://")
        for rel in entry.related:
            assert kb.get_entry(rel) is not None
