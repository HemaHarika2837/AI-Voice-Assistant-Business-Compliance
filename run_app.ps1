# Launch ComplyVoice using the project's virtual environment.
# Usage:  .\run_app.ps1
# Clears PYTHONPATH for this process only, so packages from another Python
# installation cannot leak into the venv.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = ""
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "Virtual environment not found. Run the setup steps in docs/INSTALLATION.md first." -ForegroundColor Yellow
    exit 1
}
.\.venv\Scripts\python.exe scripts\init_db.py
.\.venv\Scripts\python.exe -m streamlit run app.py @args
