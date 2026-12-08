import io
import wave

from compliance_assistant.services.voice_service import VoiceService, browser_tts_html, strip_markdown


def _silent_wav(seconds: float = 0.5, rate: int = 16000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(rate * seconds))
    return buffer.getvalue()


def test_strip_markdown_makes_text_speakable():
    md = "#### Title\n\n- **CGST** @ 9%: ₹900\n| a | b |\n|---|---|\n[link](https://x.y)"
    spoken = strip_markdown(md)
    assert "*" not in spoken and "#" not in spoken and "|" not in spoken
    assert "9 percent" in spoken and "rupees 900" in spoken and "link" in spoken


def test_transcribe_handles_missing_audio():
    result = VoiceService().transcribe(None)
    assert not result.ok and "No audio" in result.error


def test_transcribe_handles_garbage_audio():
    result = VoiceService().transcribe(b"definitely not a wav file")
    assert not result.ok and result.error


def test_transcribe_rejects_oversized_audio():
    result = VoiceService().transcribe(b"\x00" * (11 * 1024 * 1024))
    assert not result.ok and "too long" in result.error


def test_transcribe_silence_reports_error_not_crash(monkeypatch):
    import speech_recognition as sr

    def fake_recognize(self, audio, language=None, **_):
        raise sr.UnknownValueError()

    monkeypatch.setattr(sr.Recognizer, "recognize_google", fake_recognize)
    result = VoiceService().transcribe(_silent_wav())
    assert not result.ok and "couldn't understand" in result.error


def test_transcribe_success_path(monkeypatch):
    import speech_recognition as sr

    monkeypatch.setattr(sr.Recognizer, "recognize_google", lambda self, audio, language=None, **_: " what is gst ")
    result = VoiceService("en-IN").transcribe(_silent_wav())
    assert result.ok and result.text == "what is gst"


def test_transcribe_network_failure(monkeypatch):
    import speech_recognition as sr

    def offline(self, audio, language=None, **_):
        raise sr.RequestError("no internet")

    monkeypatch.setattr(sr.Recognizer, "recognize_google", offline)
    result = VoiceService().transcribe(_silent_wav())
    assert not result.ok and "unreachable" in result.error


def test_synthesize_returns_none_when_gtts_fails(monkeypatch):
    import gtts

    def boom(*args, **kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(gtts, "gTTS", boom)
    assert VoiceService().synthesize("Hello there") is None
    assert VoiceService().synthesize("   ") is None


def test_browser_tts_snippet_escapes_text():
    snippet = browser_tts_html('Say "</script><b>hi</b>')
    assert "speechSynthesis" in snippet
    assert "</script><b>" not in snippet.split("<script>")[1].split("</script>")[0]
