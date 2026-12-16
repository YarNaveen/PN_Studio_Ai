# PN Studio AI - backend setup (Windows PowerShell)
# Creates .venv with Python 3.11 and installs the backend + dev tools.
# Run from the project root:   .\scripts\setup_backend.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "1/4 Creating virtual environment .venv (Python 3.11)..."
if (-not (Test-Path ".venv")) {
    py -3.11 -m venv .venv
}

Write-Host "2/4 Upgrading pip..."
# --use-feature=truststore: use the Windows certificate store (needed on networks that inspect HTTPS)
& .\.venv\Scripts\python.exe -m pip install --use-feature=truststore --upgrade pip

Write-Host "3/4 Installing backend + dev tools..."
& .\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"

# Windows App Control blocks SQLAlchemy's unsigned compiled (.pyd) speed-ups.
# Reinstall it as pure Python (same features, a bit slower). Linux/Docker keeps the fast version.
Write-Host "    Reinstalling SQLAlchemy as pure Python (App Control workaround)..."
$sqlaVersion = (& .\.venv\Scripts\python.exe -m pip show sqlalchemy | Select-String "^Version:").ToString().Split(" ")[1]
$env:DISABLE_SQLALCHEMY_CEXT = "1"
& .\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps --no-binary sqlalchemy "sqlalchemy==$sqlaVersion"
$env:DISABLE_SQLALCHEMY_CEXT = ""

Write-Host "4/4 Installing git pre-commit hooks..."
& .\.venv\Scripts\python.exe -m pre_commit install

if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
    Write-Host "Created .env from .env.example - fill in DATABASE_URL (Supabase)."
}
Write-Host "Done. Test with:  .\.venv\Scripts\python -m pytest backend"
