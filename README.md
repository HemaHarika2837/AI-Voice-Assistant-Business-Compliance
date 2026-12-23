# ComplyVoice — AI Voice Assistant for Business Compliance

A voice- and text-driven assistant that helps small businesses in India understand
**GST compliance**, calculate **CGST / SGST / IGST** exactly, track **filing reminders**
and organise **expense receipts** — built with Python, Streamlit, SQLite and Google Gemini.

> **General guidance only — not tax or legal advice.** The assistant explains concepts and
> tracks tasks; it does **not** file returns or make payments. Always confirm current
> rates and due dates on [gst.gov.in](https://www.gst.gov.in).

![Python](https://img.shields.io/badge/python-3.11-blue)
![Streamlit](https://img.shields.io/badge/streamlit-1.68-ff4b4b)
![Tests](https://img.shields.io/badge/tests-245%20passing-brightgreen)
![SQLite](https://img.shields.io/badge/database-SQLite-003b57)

---

## Features

**🎙️ AI voice assistant**
- Chat interface with **text and voice input** (browser microphone → speech-to-text).
- **Spoken replies** (gTTS Indian-English voice, browser speech fallback when offline).
- Every answer is labelled by origin: **🧮 Exact calculation**, **📘 Curated reference**
  or **✨ AI-generated** — so verified information is never confused with generated text.
- Retrieval-augmented answers: curated GST notes are injected into the Gemini prompt.
- **Works without an API key** (offline mode) and degrades gracefully on API errors,
  quota limits or network failures, with a clear notice.
- Persistent conversation history (restored after restart), new/clear conversation.

**📅 Date-aware GST rates** (the part existing assistants miss)
- GST rates changed on 22 Sep 2025. Ask *"TV: advance received 12 Sep 2025, invoice dated
  14 Sep 2025, delivered 28 Sep 2025. Which rate applies?"* and it applies Section 14 of the
  CGST Act: **28%**, not today's 18%.
- 388 goods with old and new rates, extracted from the official release.
- On 46 dated questions: **45 correct, 0 wrong, 1 declined**. Always using today's rate: 22 correct, 23 wrong.
- It asks for a missing date instead of guessing. The AI never chooses a rate.
- Method, first-run scores and limits: [docs/RELATED_WORK.md](docs/RELATED_WORK.md).

![Rate-Change Checker](docs/screenshots/rate_checker.jpg)

**🧮 GST calculator**
- CGST + SGST (intra-state) or IGST (inter-state), GST-exclusive or GST-inclusive.
- Multi-item invoice calculator (editable table, per-line GST, CSV export).
- Deterministic `Decimal` arithmetic with half-up rounding — **the AI never does the maths**.
- Ask in chat too: *"How much IGST is on 1.5 lakh at 5% inclusive?"*

**📘 Compliance guide** — 19 curated topics (GST basics, CGST/SGST/IGST, registration,
GSTIN format, returns, due-date patterns, QRMP, composition, invoice rules, ITC,
reverse charge, e-invoicing, rates, records) with official source links and search.

**⏰ Reminders** — add, edit, delete, complete/reopen; upcoming (7/30/90 days),
overdue detection, priorities, categories (GSTR-1, GSTR-3B, CMP-08…), CSV export.

**🧾 Receipts** — upload PDF/PNG/JPG with **type, signature and size validation**; vendor,
date, amount, GST and category; search by text/category/date; image preview, download,
delete; category and monthly spend charts.

**📊 Dashboard** — total receipts, recorded expenses, pending/completed reminders,
monthly and category charts, upcoming deadlines, recent activity, quick GST calculator
and "ask the assistant" shortcut.

**⚙️ Settings** — business profile with **GSTIN validation** (format, state code and
checksum), AI connection test, database statistics, clear chat history.

## Screenshots

| Dashboard | AI assistant |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.jpg) | ![Assistant](docs/screenshots/assistant.jpg) |
| **GST calculator** | **Reminders** |
| ![Calculator](docs/screenshots/calculator.jpg) | ![Reminders](docs/screenshots/reminders.jpg) |

*Screenshots use sample data from `scripts/seed_demo_data.py`.*

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| UI | Streamlit 1.68 (multipage `st.navigation`, custom CSS design system), Plotly charts |
| Database | SQLite (`sqlite3`, foreign keys, CHECK constraints, indexes) |
| Generative AI | Google Gemini via `google-genai` SDK (optional) |
| Speech-to-text | Browser recording (`st.audio_input`) + `SpeechRecognition` (Google Web Speech) |
| Text-to-speech | `gTTS`, fallback to browser Web Speech API |
| Data | pandas (summaries, exports) |
| Config / logging | `python-dotenv`, `logging` with rotating file handler |
| Testing | pytest + Streamlit `AppTest` (245 tests) |

## Architecture

```
views/ (Streamlit pages) ──► compliance_assistant/ui (theme, components, cached container)
                                   │
                     container.py  ▼  (composition root, built from Settings/.env)
   services/ ── ai_service ──► gst_calculator   (exact maths)
                    │      ├─► rate_history     (dated rates + Section 14)
                    │      └─► gst_knowledge    (curated reference)
                    └──────► Gemini API (optional, with fallback)
              ── voice_service ──► SpeechRecognition / gTTS
              ── reminder / receipt / conversation / business / activity services
                                   │
                     database.py   ▼   SQLite  +  data/uploads/<uuid>.<ext>
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the request flow and design decisions,
and [docs/DATABASE.md](docs/DATABASE.md) for the schema.

```
AI-Voice-Assistant-Business-Compliance/
├── app.py                      # entry point: page config, theme, navigation
├── views/                      # one file per page
├── compliance_assistant/
│   ├── config.py               # Settings from environment / .env
│   ├── logging_config.py       # rotating file logs
│   ├── database.py             # schema + transactional connections
│   ├── validators.py           # amounts, dates, GSTIN checksum, email…
│   ├── exceptions.py           # typed, user-safe errors
│   ├── container.py            # wires all services together
│   ├── services/               # ai, voice, gst_calculator, gst_knowledge,
│   │                           # reminder, receipt, conversation, business, activity
│   └── ui/                     # theme tokens/CSS, components, Streamlit context
├── benchmark/                  # frozen question sets + evaluate.py
├── tests/                      # pytest suite (unit + headless UI)
├── scripts/                    # init_db.py, seed_demo_data.py
├── docs/                       # architecture, database, installation, testing, interview guide
├── assets/                     # logo
├── .streamlit/config.toml      # theme, localhost-only server
├── .env.example                # configuration template (no secrets)
└── requirements.txt
```

## Quick start (Windows PowerShell)

```powershell
git clone https://github.com/<your-username>/AI-Voice-Assistant-Business-Compliance.git
cd AI-Voice-Assistant-Business-Compliance
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env          # optionally add GEMINI_API_KEY
.\run_app.ps1                        # opens http://localhost:8501
```

macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && streamlit run app.py`.

Full instructions and troubleshooting: [docs/INSTALLATION.md](docs/INSTALLATION.md).

### Enabling AI answers (optional)

1. Get a free key at [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Put it in `.env`: `GEMINI_API_KEY=...` (optionally `GEMINI_MODEL=gemini-2.5-flash`).
3. Restart the app and use **Settings → AI & voice → Test AI connection**.

Without a key the app runs in **offline mode**: calculator, reminders, receipts, the
compliance guide and curated chat answers all keep working.

## Usage

- **Ask by voice:** AI Voice Assistant → *Ask with your voice* → record → stop. The transcript
  is shown, then answered (and read aloud if enabled).
- **Ask by text:** type in the chat box, or click a suggested question.
- **Calculations in chat:** *"Calculate 18% GST on 25,000"*, *"IGST on 1.5 lakh at 5% inclusive"*.
- **Reminders:** Reminders → *Add reminder*; use Done / Edit / Delete on each card.
- **Receipts:** Receipts → *Upload receipt*; filter in *All receipts*; charts in *Insights*.
- **Demo data:** `.\.venv\Scripts\python.exe scripts\seed_demo_data.py` (records prefixed "Sample:").

## Testing

```powershell
.\run_tests.ps1
```

245 tests cover date-aware rates, GST maths and rounding, validation (incl. GSTIN checksum), database
constraints and persistence, reminder/receipt CRUD and search, file-upload security,
AI routing and fallback (with a fake Gemini), voice error handling, and headless
rendering of every page. Details: [docs/TESTING.md](docs/TESTING.md).

## Security & privacy

- API keys only in `.env` (git-ignored); `.env.example` has no secrets; keys are never logged or displayed.
- `data/` (database, uploaded receipts) and `logs/` are git-ignored.
- Uploads: extension allow-list + file-signature check + size limit; stored under random UUID names.
- Parameterised SQL everywhere; transactions roll back on error.
- Streamlit server bound to `localhost` only.

## Limitations

- Dated rates cover goods only, one rate change, and dates from 1 Jan 2025; see [related work](docs/RELATED_WORK.md#limits).
- GST content is general and hand-curated; rules, rates and due dates change by notification.
- Speech recognition and gTTS require internet; voice recording requires browser microphone permission.
- Single-user, local app (no authentication) — designed for one business on one machine.

## Documentation

- [Related work and evaluation](docs/RELATED_WORK.md)
- [Architecture](docs/ARCHITECTURE.md) · [Database](docs/DATABASE.md) · [Installation](docs/INSTALLATION.md)
- [Testing](docs/TESTING.md) · [Interview guide](docs/INTERVIEW_GUIDE.md)
