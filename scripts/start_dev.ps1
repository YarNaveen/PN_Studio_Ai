# PN Studio AI - start development servers
# Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1            # real AI engine (WanGP)
#   powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1 -Mock      # fake AI engine (fast, no GPU)
# Starts: the worker (new window) + the API (this window). Web studio (Phase 6) adds a third window.

param([switch]$Mock)

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Py = Join-Path $Root ".venv\Scripts\python.exe"

$engine = if ($Mock) { "mock" } else { "config" }
Write-Host "Starting worker (engine: $engine) in a new window..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root'; `$env:PYTHONPATH='backend'; & '$Py' -m pn_studio.worker --engine $engine"

$web = Join-Path $Root "web\package.json"
if (Test-Path $web) {
    Write-Host "Starting web studio on http://localhost:5173 in a new window..."
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\web'; npm run dev"
}

Write-Host "Starting API on http://127.0.0.1:8000  (docs: http://127.0.0.1:8000/docs)"
& $Py -m uvicorn pn_studio.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --reload-dir backend
