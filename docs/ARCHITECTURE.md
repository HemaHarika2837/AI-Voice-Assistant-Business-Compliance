# Architecture

ComplyVoice is a layered Streamlit application. The UI never talks to SQLite
or external APIs directly; it calls **services**, which own validation,
business rules and persistence.

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Presentation  (Streamlit)                                                │
│  app.py ── st.navigation ──► views/dashboard.py   views/assistant.py      │
│                              views/calculator.py  views/compliance_guide  │
│                              views/reminders.py   views/receipts.py       │
│                              views/settings.py                            │
│  compliance_assistant/ui/  theme.py · components.py · context.py          │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │  get_container()  (cached once per process)
┌───────────────────────────────▼──────────────────────────────────────────┐
│  Composition root:  compliance_assistant/container.py                     │
│  builds every service from Settings (config.py ← .env)                    │
└───────────────────────────────┬──────────────────────────────────────────┘
┌───────────────────────────────▼──────────────────────────────────────────┐
│  Services (compliance_assistant/services/)                                │
│  ai_service ──► gst_calculator (exact maths)                              │
│     │      └──► gst_knowledge  (curated reference)                        │
│     └──► GeminiGenerator ──────────────► Google Gemini API (optional)     │
│  voice_service ─► SpeechRecognition ───► Google Web Speech (STT)          │
│                └► gTTS ────────────────► Google TTS  (fallback: browser)  │
│  reminder_service · receipt_service · conversation_service                │
│  business_service · activity_service                                      │
│  validators.py · exceptions.py · logging_config.py                        │
└───────────────────────────────┬──────────────────────────────────────────┘
┌───────────────────────────────▼──────────────────────────────────────────┐
│  Persistence:  database.py → SQLite file (data/compliance.db)             │
│                receipt files → data/uploads/<uuid>.<ext>                  │
└──────────────────────────────────────────────────────────────────────────┘
```

## Request flow: a voice question

1. `views/assistant.py` renders `st.audio_input`; the **browser** records the
   microphone and sends WAV bytes to the server.
2. A SHA-256 digest of the bytes prevents re-processing the same clip on
   Streamlit reruns.
3. `VoiceService.transcribe()` reads the WAV with `speech_recognition.AudioFile`
   and calls `recognize_google(language="en-IN")`. Errors become friendly
   messages (`TranscriptionResult.error`), never exceptions.
4. The text goes to `AIService.ask()`:
   - `parse_calculation_request()` — if the question is arithmetic
     ("18% GST on 25,000"), `calculate_gst()` answers exactly → **Exact calculation**.
   - `answer_rate_question()`: if it asks for a product's GST rate, the dated table and
     Section 14 decide, or the reply asks for the missing fact → **Dated rate table**.
   - `gst_knowledge.search()` ranks curated entries by keyword phrases + token overlap.
   - With a Gemini key: curated entries are injected into the system prompt
     (retrieval-augmented generation) → **AI-generated**.
   - Without a key, or if Gemini fails: the best curated entry is returned
     with a notice → **Curated reference**.
5. Both messages are stored in `conversations` (with `source` and `input_mode`).
6. If "Read replies aloud" is on, `VoiceService.synthesize()` creates an MP3 with
   gTTS; if that fails the browser's `speechSynthesis` speaks instead.

## Key design decisions

| Decision | Why |
|---|---|
| **LLM never does arithmetic** | LLMs can make numeric mistakes; tax amounts must be exact and reproducible. |
| **LLM never chooses a tax rate** | A model or static notes tend to give today's rate for an old sale. Versioned data plus Section 14 is checkable, and it can decline. |
| **`Decimal` + half-up rounding; money stored as integer paise** | Avoids binary float errors (`0.1 + 0.2 ≠ 0.3`). |
| **Curated knowledge base separate from AI output, with visible source labels** | Users can tell verified reference text from generated text; app stays useful offline. |
| **Dependency injection (`TextGenerator` protocol)** | Tests swap Gemini for a fake; no network or key needed to test fallback logic. |
| **Composition root (`container.py`)** | One place wires services; tests build an isolated app against a temp DB. |
| **One SQLite connection per unit of work** | Streamlit runs scripts in threads; short-lived connections avoid cross-thread issues. Transactions commit/rollback automatically. |
| **Uploaded files saved under random UUID names + magic-byte check** | Prevents path traversal, overwrites and disguised executables. |
| **`st.cache_resource` for the container** | Services/clients created once per process, not on every rerun. |
| **Server bound to `localhost`** | Private receipts are not exposed to the local network. |

## Module responsibilities

| Module | Responsibility |
|---|---|
| `config.py` | Loads `.env` into an immutable `Settings`; treats blank/placeholder keys as "not configured"; `repr` never shows the key. |
| `logging_config.py` | Rotating file log `logs/app.log` (1 MB × 3) + console warnings. |
| `database.py` | Schema DDL, `initialize()` (idempotent, records `PRAGMA user_version`), transactional `connect()`. |
| `validators.py` | Amount/rate/date/text/email/GSTIN validation (GSTIN: regex + state code + mod-36 checksum). |
| `services/gst_calculator.py` | CGST/SGST/IGST, inclusive/exclusive, multi-line invoices, Indian number formatting, NL calc parsing. |
| `services/rate_history.py` | Versioned rates, product and date extraction, Section 14, declining when unclear. |
| `services/gst_knowledge.py` | 19 curated GST topics with official source links and a keyword search. |
| `services/ai_service.py` | Routing (calculator → dated rates → reference → Gemini → fallback), Gemini client, friendly error mapping. |
| `services/voice_service.py` | STT via SpeechRecognition, TTS via gTTS, browser TTS fallback, markdown → speakable text. |
| `services/reminder_service.py` | Reminder CRUD, status changes, upcoming/overdue queries, stats. |
| `services/receipt_service.py` | File validation & storage, receipt CRUD, search filters, pandas summaries. |
| `services/conversation_service.py` | Chat persistence by session; restores the latest conversation after restart. |
| `services/business_service.py` | Business profile with GSTIN ↔ state consistency check. |
| `services/activity_service.py` | "Recent activity" feed, written inside the caller's transaction. |
| `ui/*` | Design tokens/CSS, reusable components (cards, pills, badges), cached container. |
