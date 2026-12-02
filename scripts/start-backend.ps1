$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Please run setup first." }
& ".\.venv\Scripts\python.exe" -m backend.run
