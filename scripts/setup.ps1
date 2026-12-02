$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function Run-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $Program" }
}
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Run-Checked "py" @("-3.11", "-m", "venv", ".venv")
}
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Run-Checked ".\.venv\Scripts\python.exe" @("-m", "pip", "install", "-r", "backend\requirements.txt")
Run-Checked "npm.cmd" @("--prefix", "frontend", "ci")
Run-Checked ".\.venv\Scripts\python.exe" @("-m", "backend.scripts.init_db", "--demo")
Run-Checked ".\.venv\Scripts\python.exe" @("-m", "backend.scripts.create_templates")
Write-Host "Setup complete. Run .\start.bat, or start all three services with scripts\start-*.ps1."
