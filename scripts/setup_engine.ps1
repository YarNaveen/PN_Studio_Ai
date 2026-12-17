# PN Studio AI - AI engine (WanGP) setup. Free + open source (github.com/deepbeepmeep/Wan2GP).
# Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_engine.ps1
#
# What it does (safe to run again):
#   1. clones WanGP into engine\Wan2GP (git-ignored)
#   2. makes WanGP's OWN Python 3.11 venv (keeps PyTorch away from the backend venv)
#   3. installs PyTorch with CUDA 13 (driver 610 supports it) + WanGP requirements
#      - this network breaks some downloads (InvalidChunkLength); such a package is skipped
#        and listed at the end (so far only 'mcp', which we don't use)
#   4. checks that the GPU is visible
# Models (~15-20 GB) download automatically from Hugging Face on the first AI render (no login).

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Engine = Join-Path $Root "engine\Wan2GP"
$Py = Join-Path $Engine "venv\Scripts\python.exe"

if (-not (Test-Path $Engine)) {
    Write-Host "1) Cloning WanGP..."
    git clone --depth 1 https://github.com/deepbeepmeep/Wan2GP.git $Engine
} else { Write-Host "1) WanGP already cloned." }

if (-not (Test-Path $Py)) {
    Write-Host "2) Creating WanGP venv (Python 3.11)..."
    py -3.11 -m venv (Join-Path $Engine "venv")
    & $Py -m pip install --use-feature=truststore --upgrade pip   # truststore: this network inspects HTTPS
} else { Write-Host "2) WanGP venv exists." }

Write-Host "3) Installing PyTorch (CUDA 13)..."
& $Py -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130
& $Py -m pip install truststore   # model downloads use the Windows certificate store

Write-Host "   Installing WanGP requirements (skipping downloads that break)..."
$req = Join-Path $env:TEMP "wangp_req.txt"
Copy-Item (Join-Path $Engine "requirements.txt") $req -Force
$skipped = @()
for ($i = 1; $i -le 6; $i++) {
    $log = & $Py -m pip install -v --retries 3 -r $req 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { Write-Host "   Requirements OK."; break }
    if ($log -notmatch "InvalidChunkLength") { Write-Host $log; throw "pip install failed" }
    # The broken download is the package AFTER the last one pip finished collecting.
    $last = ([regex]::Matches($log, "(?m)^Collecting ([A-Za-z0-9_.\-]+)") | Select-Object -Last 1).Groups[1].Value
    $lines = Get-Content $req
    $idx = [array]::FindIndex([string[]]$lines, [Predicate[string]]{ param($l) $l -match "^$([regex]::Escape($last))([=<>@; ]|$)" })
    $next = $idx + 1
    while ($next -lt $lines.Count -and ($lines[$next] -match "^\s*(#|$)")) { $next++ }
    if ($idx -lt 0 -or $next -ge $lines.Count) { throw "Could not find the broken package" }
    $skipped += $lines[$next]
    Write-Host "   Broken download -> skipping '$($lines[$next])'"
    $lines | Where-Object { $_ -ne $lines[$next] } | Set-Content $req
}
if ($skipped.Count) { Write-Host "   Skipped: $($skipped -join ', ')" }

Write-Host "4) GPU check..."
& $Py -c "import torch; print('torch', torch.__version__, 'CUDA', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
Push-Location $Engine
& $Py -c "from shared.api import init; print('WanGP API OK')"
Pop-Location
Write-Host "Done. Test: .venv\Scripts\python -m pn_studio.cli job --photos <folder> --occasion birthday --stage final --engine local_wangp --ai-clips 1"
