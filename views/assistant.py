"""AI Voice Assistant: chat UI with text + voice input and spoken replies."""

from __future__ import annotations

import hashlib

import streamlit as st
import streamlit.components.v1 as components

from compliance_assistant.exceptions import ComplianceAppError
from compliance_assistant.services.ai_service import AssistantReply, ReplySource
from compliance_assistant.services.voice_service import browser_tts_html
from compliance_assistant.ui.components import banner, esc, page_header, source_badge
from compliance_assistant.ui.context import get_container

c = get_container()

SUGGESTIONS = [
    "What is the difference between CGST, SGST and IGST?",
    "Who needs to register for GST?",
    "What details must a tax invoice contain?",
    "Calculate 18% GST on 25,000",
    "What GST rate applied to shampoo sold on 10 August 2025?",
    "Can you file my GST return?",
]

# ------------------------------------------------------------ session ---
if "chat_session_id" not in st.session_state:
    st.session_state.chat_session_id = c.conversations.latest_session_id() or c.conversations.new_session_id()
session_id: str = st.session_state.chat_session_id
st.session_state.setdefault("speak_replies", True)

page_header(
    "AI Voice Assistant",
    "Ask GST questions by typing or speaking. Answers are labelled by where they come from.",
    eyebrow="Workspace",
)

if c.ai.ai_available:
    banner(f"✨ <b>Gemini connected</b> ({esc(c.ai.model_name)}). Open-ended questions get AI answers grounded in the curated GST reference.", "ok")
else:
    banner(
        "📘 <b>Offline mode</b> - no Gemini API key configured. You'll get curated reference answers and exact "
        "calculations; add <code>GEMINI_API_KEY</code> to <code>.env</code> for conversational AI answers.",
        "warn",
    )

# ------------------------------------------------------------ controls ---
ctrl_speak, ctrl_new, ctrl_clear = st.columns([2, 1, 1], vertical_alignment="center")
ctrl_speak.toggle("🔊 Read replies aloud", key="speak_replies")
if ctrl_new.button("New chat", icon=":material/add_comment:", width="stretch"):
    st.session_state.chat_session_id = c.conversations.new_session_id()
    st.rerun()
if ctrl_clear.button("Clear chat", icon=":material/delete_sweep:", width="stretch"):
    c.conversations.clear_session(session_id)
    st.toast("Conversation cleared", icon="🧹")
    st.rerun()

st.markdown(
    "<div class='cv-row-meta' style='margin:.75rem 0 .25rem'>Answer labels: "
    f"{source_badge('calculator')} deterministic maths · {source_badge('knowledge_base')} hand-curated GST notes "
    f"· {source_badge('rate_table')} official rates by date "
    f"· {source_badge('ai')} written by Gemini - verify before acting</div>",
    unsafe_allow_html=True,
)


def render_assistant(content: str, source: str | None, notice: str | None = None, references=None) -> None:
    st.markdown(source_badge(source), unsafe_allow_html=True)
    if notice:
        st.warning(notice, icon="⚠️")
    st.markdown(content)
    if references and source == ReplySource.AI.value:
        st.caption("Grounded on curated notes: " + " · ".join(references))
    if source == ReplySource.AI.value:
        st.caption("AI-generated explanation - general guidance only. Confirm specifics on gst.gov.in or with a CA.")


def speak(text: str) -> None:
    audio = c.voice.synthesize(text)
    if audio:
        st.audio(audio, format="audio/mp3", autoplay=True)
    else:
        components.html(browser_tts_html(text), height=24)


def handle_question(question: str, input_mode: str) -> None:
    history = [(m.role, m.content) for m in c.conversations.history(session_id, limit=12)]
    try:
        c.conversations.add_message(session_id, "user", question, input_mode=input_mode)
    except ComplianceAppError as exc:
        st.error(str(exc))
        return
    with st.chat_message("user", avatar="🎙️" if input_mode == "voice" else "👤"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Thinking…"):
            try:
                reply: AssistantReply = c.ai.ask(question, history)
            except Exception as exc:  # last-resort guard: the chat must never crash
                reply = AssistantReply(f"Sorry, something went wrong ({type(exc).__name__}). Please try again.",
                                       ReplySource.FALLBACK)
        render_assistant(reply.content, reply.source.value, reply.notice, reply.references)
        stored = reply.content if not reply.notice else f"> ⚠️ {reply.notice}\n\n{reply.content}"
        c.conversations.add_message(session_id, "assistant", stored, source=reply.source.value)
        if st.session_state.speak_replies:
            with st.spinner("Generating speech…"):
                speak(reply.content)


# ------------------------------------------------------------ voice input ---
with st.expander("🎙️ Ask with your voice", expanded=True):
    st.caption("Click the microphone, speak your question, then click stop. Your browser will ask for microphone permission. "
               "Speech is transcribed with Google Web Speech (internet required).")
    audio = st.audio_input("Record your question", key="voice_input", label_visibility="collapsed")
    if audio is not None:
        data = audio.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        if st.session_state.get("last_audio_digest") != digest:
            st.session_state.last_audio_digest = digest
            with st.spinner("Transcribing…"):
                result = c.voice.transcribe(data)
            if result.ok:
                st.success(f"Heard: “{result.text}”")
                st.session_state["pending_voice_question"] = result.text
            else:
                st.error(result.error)

# ------------------------------------------------------------ history ---
messages = c.conversations.history(session_id)
if not messages:
    with st.container(border=True):
        st.markdown("**Try asking**")
        cols = st.columns(2)
        for i, suggestion in enumerate(SUGGESTIONS):
            if cols[i % 2].button(suggestion, key=f"sugg_{i}", width="stretch"):
                st.session_state["pending_question"] = suggestion
                st.rerun()

for m in messages:
    if m.role == "user":
        with st.chat_message("user", avatar="🎙️" if m.input_mode == "voice" else "👤"):
            st.markdown(m.content)
    else:
        with st.chat_message("assistant", avatar="🤖"):
            render_assistant(m.content, m.source)

# ------------------------------------------------------------ dispatch ---
typed = st.chat_input("Ask about GST, invoices, filing or calculations…")
if typed:
    handle_question(typed.strip(), "text")
elif st.session_state.get("pending_voice_question"):
    handle_question(st.session_state.pop("pending_voice_question"), "voice")
elif st.session_state.get("pending_question"):
    handle_question(st.session_state.pop("pending_question"), "text")
