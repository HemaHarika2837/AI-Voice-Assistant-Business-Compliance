"""Voice processing: speech-to-text and text-to-speech.

* **Speech-to-text:** the browser records audio (``st.audio_input`` -> WAV bytes);
  ``SpeechRecognition`` sends it to the free Google Web Speech API. No PyAudio /
  local microphone driver is needed on the server.
* **Text-to-speech:** ``gTTS`` produces an MP3 (Indian-English voice). If that
  fails (offline), the UI falls back to the browser's built-in
  ``speechSynthesis`` API via :func:`browser_tts_html`.
"""

from __future__ import annotations

import html
import io
import json
import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_TTS_CHARS = 1200


@dataclass(frozen=True)
class TranscriptionResult:
    text: str | None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return bool(self.text)


def strip_markdown(text: str) -> str:
    """Make markdown speakable: drop tables, symbols, links and emphasis."""
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("|")]
    text = "\n".join(lines)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # links
    text = re.sub(r"[*_`#>]+", "", text)
    text = text.replace("₹", "rupees ").replace("%", " percent")
    text = re.sub(r"^\s*[-•]\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


class VoiceService:
    def __init__(self, language: str = "en-IN"):
        self.language = language

    # ---------------------------------------------------------------- STT ---
    def transcribe(self, audio_bytes: bytes | None) -> TranscriptionResult:
        if not audio_bytes:
            return TranscriptionResult(None, "No audio was recorded.")
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            return TranscriptionResult(None, "Recording is too long - please keep it under a minute.")
        try:
            import speech_recognition as sr
        except ImportError:
            return TranscriptionResult(None, "SpeechRecognition is not installed.")

        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
                audio = recognizer.record(source)
        except (ValueError, EOFError, OSError) as exc:
            logger.warning("Unreadable audio: %s", exc)
            return TranscriptionResult(None, "Could not read the recording. Please try again.")

        try:
            text = recognizer.recognize_google(audio, language=self.language)
        except sr.UnknownValueError:
            return TranscriptionResult(None, "Sorry, I couldn't understand the audio. Please speak clearly and try again.")
        except sr.RequestError as exc:
            logger.warning("Speech API request failed: %s", exc)
            return TranscriptionResult(None, "The speech recognition service is unreachable. Check your internet connection or type your question.")
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Unexpected transcription error")
            return TranscriptionResult(None, f"Speech recognition failed ({type(exc).__name__}).")

        text = (text or "").strip()
        logger.info("Transcribed %d characters of speech", len(text))
        return TranscriptionResult(text or None, None if text else "No speech detected.")

    # ---------------------------------------------------------------- TTS ---
    def synthesize(self, text: str) -> bytes | None:
        """Return MP3 bytes for ``text`` or ``None`` if gTTS is unavailable."""
        speakable = strip_markdown(text)[:MAX_TTS_CHARS]
        if not speakable:
            return None
        try:
            from gtts import gTTS

            buffer = io.BytesIO()
            gTTS(text=speakable, lang="en", tld="co.in").write_to_fp(buffer)
            data = buffer.getvalue()
            return data or None
        except Exception as exc:
            logger.warning("gTTS failed (%s); browser speech fallback will be used", type(exc).__name__)
            return None


def browser_tts_html(text: str) -> str:
    """Tiny HTML/JS snippet that speaks ``text`` using the browser's Web Speech API."""
    payload = json.dumps(strip_markdown(text)[:MAX_TTS_CHARS])
    return f"""
<div style="font-family:Inter,sans-serif;font-size:12px;color:#64748b">🔊 {html.escape('Speaking with browser voice…')}</div>
<script>
  try {{
    const u = new SpeechSynthesisUtterance({payload});
    u.lang = "en-IN"; u.rate = 1.0;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }} catch (e) {{ console.warn("speechSynthesis unavailable", e); }}
</script>
"""
