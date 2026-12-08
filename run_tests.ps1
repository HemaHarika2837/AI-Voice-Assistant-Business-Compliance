# Run the automated test suite.  Usage:  .\run_tests.ps1   (extra args go to pytest, e.g. -k reminders)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = ""
.\.venv\Scripts\python.exe -m pytest @args
