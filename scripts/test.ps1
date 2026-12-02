$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
& ".\.venv\Scripts\python.exe" -m pytest backend/tests -q
if ($LASTEXITCODE -ne 0) { throw "Backend tests failed." }
& npm.cmd --prefix frontend test
if ($LASTEXITCODE -ne 0) { throw "Frontend tests failed." }
& npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
Write-Host "Tests and build passed."
