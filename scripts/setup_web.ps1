# PN Studio AI - web studio setup (React + Vite + TypeScript + Tailwind)
# Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_web.ps1
# Needs Node.js 22+ (free). NODE_USE_SYSTEM_CA=1 makes npm trust the Windows
# certificate store (this network inspects HTTPS); TLS checks stay on.

$Root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $Root "web")
$env:NODE_USE_SYSTEM_CA = "1"

Write-Host "Installing web packages (npm ci)..."
npm ci --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw "npm ci failed" }

if (-not (Test-Path ".env.local")) {
    Copy-Item ".env.example" ".env.local"
    Write-Host "Created web\.env.local (set VITE_PN_API_KEY only if PN_API_KEY is set in .env)."
}

Write-Host "Checking the build..."
npm run build
Write-Host "Done. Start everything with: powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1"
