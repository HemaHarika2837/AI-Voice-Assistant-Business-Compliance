# Installation Guide (Windows)

Tested on Windows 11 with **Python 3.11**. Python 3.10–3.13 should also work.

## 1. Get the code

```powershell
git clone https://github.com/<your-username>/AI-Voice-Assistant-Business-Compliance.git
cd AI-Voice-Assistant-Business-Compliance
```

## 2. Create a virtual environment and install dependencies

```powershell
py -3.11 -m venv .venv
$env:PYTHONPATH = ""          # see "Troubleshooting" below
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Configure environment variables

```powershell
Copy-Item .env.example .env
notepad .env
```

- `GEMINI_API_KEY` — optional. Get a free key at <https://aistudio.google.com/app/apikey>.
  Leave blank to run in **offline mode** (calculator, reminders, receipts and curated
  GST answers all still work).
- Other values have sensible defaults (see comments in `.env.example`).

## 4. Initialise the database (optional — also happens automatically)

```powershell
.\.venv\Scripts\python.exe scripts\init_db.py
```

Optional sample data for demos (every record is prefixed "Sample:"):

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo_data.py
```

## 5. Run

```powershell
.\run_app.ps1
```

or directly:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open <http://localhost:8501>. The server only listens on `localhost`.

If PowerShell blocks the script ("running scripts is disabled"), allow local scripts for
your user once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Voice requirements

- **Microphone input** uses the browser (Chrome/Edge recommended). Allow microphone
  access when prompted. Works on `localhost` without HTTPS.
- **Speech-to-text** and **gTTS** need an internet connection. Offline, type your
  question; spoken replies fall back to the browser's built-in voice.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ImportError: Unable to import required dependency numpy` or packages load from another Python version | A global `PYTHONPATH` points at another Python's site-packages. Clear it for the session with `$env:PYTHONPATH = ""` (the `run_app.ps1` / `run_tests.ps1` scripts do this), or remove it permanently in *System Properties → Environment Variables*. |
| "Offline mode" even though you set a key | Make sure the file is named `.env` (not `.env.txt`) in the project root and restart the app. |
| "The Gemini API key was rejected" | Re-copy the key; check it is enabled in Google AI Studio. |
| "The configured Gemini model was not found" | Set `GEMINI_MODEL` to a model available to your key (e.g. `gemini-2.5-flash`). |
| Speech service unreachable | Check internet access; corporate proxies can block the Google speech endpoint. |
