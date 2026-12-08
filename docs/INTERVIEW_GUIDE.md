# Interview Guide

How to explain ComplyVoice in a technical interview.

## 30-second pitch

> "ComplyVoice is a Streamlit app that helps small Indian businesses with GST compliance.
> Users can ask questions by voice or text; the app transcribes speech, routes each
> question to either an exact Python GST calculator, a curated knowledge base, or Google
> Gemini, and labels every answer by its source. It also manages filing reminders and
> receipt uploads in SQLite. It's layered — UI, services, persistence — works fully
> offline without an API key, and has 136 pytest tests including headless UI tests."

## How each module works

**`app.py` + `views/`** — `app.py` sets the page config and CSS, builds the sidebar with
`st.navigation`, and runs the selected page. Each page is a short script that only calls
services; no SQL or API code lives in the UI.

**`container.py`** — the composition root. `build_container(settings)` creates the
database, initialises the schema and constructs every service. The UI caches one
container per process with `st.cache_resource`; tests build their own with a temp DB.

**`config.py`** — loads `.env` into a frozen `Settings` dataclass. Blank or placeholder
keys (e.g. `your_api_key`) count as "not configured". `__repr__` hides the key.

**`database.py`** — schema DDL with foreign keys, CHECK constraints and indexes.
`connect()` is a context manager: commit on success, rollback on error, and SQLite
errors become a user-safe `StorageError`. `initialize()` is idempotent.

**`validators.py`** — converts any input to `Decimal`, rejects negatives/NaN/huge values,
validates dates, text length, email and GSTIN (regex, state code, mod-36 checksum).

**`gst_calculator.py`** — `calculate_gst(amount, rate, transaction_type, price_mode)`:
- exclusive: CGST = SGST = taxable × rate/200 (intra-state) or IGST = taxable × rate/100.
- inclusive: taxable = amount × 100/(100+rate); GST = amount − taxable, split so CGST+SGST
  equals the total exactly.
- `parse_calculation_request()` uses regexes to pull rate, amount (incl. "lakh", "k",
  "crore"), inter-state and inclusive hints out of a sentence.

**`gst_knowledge.py`** — 19 hand-written entries with keywords and official links.
`search()` normalises text (lowercase, strip punctuation, "GSTR-3B" → "gstr3b"), scores
whole-phrase keyword hits (multi-word phrases weigh more) plus token overlap, and returns
the best matches above a threshold.

**`ai_service.py`** — the routing brain:
1. calculation → exact calculator;
2. retrieve top curated entries;
3. if Gemini is configured, send a system prompt (rules + retrieved notes) and the last
   6 messages → "AI-generated";
4. if Gemini is missing or raises → return the curated entry with a notice.
Gemini is behind a `TextGenerator` protocol, so tests inject a fake.

**`voice_service.py`** — `transcribe()` reads WAV bytes with `speech_recognition.AudioFile`
and calls Google Web Speech (`en-IN`); every failure becomes a friendly message.
`synthesize()` strips markdown (tables, `*`, `₹` → "rupees") and makes an MP3 with gTTS;
on failure the UI uses the browser's `speechSynthesis`.

**`reminder_service.py` / `receipt_service.py`** — CRUD with validation, activity logging
in the same transaction, `upcoming()`/`stats()` for reminders, and for receipts a
validated file pipeline (allow-list → magic bytes → size → UUID filename), dynamic-but-
parameterised search SQL, and pandas `groupby`/`period_range` summaries for charts.

**`conversation_service.py`** — stores messages by `session_id` with `source` and
`input_mode`; the latest session is restored on restart.

## Likely questions and answers

**Q: Why not let the LLM calculate GST?**
LLMs predict tokens; they can make arithmetic mistakes and aren't reproducible. Tax
amounts must be exact and auditable, so a deterministic `Decimal` calculator handles all
numbers, and the system prompt tells Gemini never to compute tax.

**Q: Why `Decimal` and integer paise instead of float?**
Binary floats can't represent 0.1 exactly (`0.1 + 0.2 = 0.30000000000000004`). `Decimal`
gives exact base-10 arithmetic with explicit half-up rounding; storing integer paise in
SQLite keeps sums exact in the database too.

**Q: How do you prevent hallucination?**
(1) Retrieval: curated notes go into the prompt as context. (2) Prompt rules: don't invent
dates, rates or penalties; say when unsure; recommend a CA. (3) Labelling: users see
whether text is curated or AI-generated. (4) Numbers never come from the model.
It reduces the risk but can't remove it, which is why the labels and disclaimers exist.

**Q: Is this RAG?**
Yes, a lightweight version: keyword retrieval over a small curated corpus, with the
results injected into the system prompt. At larger scale I'd use embeddings and a vector
store (e.g. FAISS or Chroma) and chunk official CBIC documents.

**Q: What happens if the API key is missing or the API fails?**
`AIService.from_settings()` returns an offline service when no key is set. During a call,
SDK exceptions are mapped to friendly messages (bad key, quota, model not found,
network) and the curated answer is returned with a warning. The chat never crashes; a
test covers each path using a fake generator.

**Q: How does voice input work in a web app?**
The browser records via `st.audio_input` (MediaRecorder) and uploads WAV bytes, so the
server needs no microphone driver or PyAudio. SpeechRecognition sends the audio to Google
Web Speech. I hash each clip so Streamlit reruns don't process the same recording twice.

**Q: Why SQLite?**
It's a single-user local app: zero setup, ACID transactions, file-based persistence. The
data access is isolated in services, so moving to PostgreSQL would mean changing the
connection layer and a few SQL dialect details.

**Q: How is the file upload secured?**
Extension allow-list, then a check that the content starts with the right signature
(`%PDF-`, PNG header, JPEG `FF D8 FF`), a size limit, and saving under a random UUID name
so user filenames can't cause path traversal or overwrite files. If the DB insert fails
the file is deleted.

**Q: How did you prevent SQL injection?**
Every value is bound with `?` placeholders. The search builds the WHERE clause dynamically
but only appends fixed SQL fragments; user text goes into parameters. A test searches for
`' OR 1=1 --` and gets zero rows.

**Q: How does the GSTIN checksum work?**
For the first 14 characters, map each to 0–35, multiply alternately by 1 and 2, add the
quotient and remainder of each product divided by 36, and the check character is
`(36 − sum mod 36) mod 36`.

**Q: How did you test a Streamlit UI?**
`streamlit.testing.v1.AppTest` runs the app headlessly. Tests switch to every page and
assert no exceptions, set widget values (calculator), submit forms (add reminder) and send
chat messages, then check the rendered markdown and the database.

**Q: How is state managed across Streamlit reruns?**
Streamlit reruns the whole script on every interaction. Long-lived objects (services, DB
wrapper, Gemini client) are in `st.cache_resource`; per-user UI state (current chat
session, last audio hash, pending question) is in `st.session_state`; persistent data is
in SQLite. Toasts are queued in session state so they survive `st.rerun()`.

**Q: What would you improve next?**
User accounts and multi-business support; embedding-based retrieval over official
documents; OCR to auto-fill receipt fields; email/WhatsApp reminder notifications;
PostgreSQL and Docker deployment; streaming AI responses; Hindi voice support.

**Q: What was the hardest bug?**
One example from this build: a global `PYTHONPATH` on the dev machine pointed at another
Python version's site-packages, so the venv imported incompatible numpy/pandas. The fix
was to clear `PYTHONPATH` in the launcher scripts and document it.
