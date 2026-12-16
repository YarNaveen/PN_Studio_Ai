# PN Studio AI - start development servers
# Phase 0: API only. Worker (Phase 5) and web (Phase 6) are added later.
# Run from the project root:   .\scripts\start_dev.ps1

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "Starting API on http://127.0.0.1:8000  (docs: http://127.0.0.1:8000/docs)"
& .\.venv\Scripts\python.exe -m uvicorn pn_studio.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
