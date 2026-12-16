# PN Studio AI - delete all local runtime data (uploads, previews, outputs, temp, logs, local SQLite DB).
# Does NOT touch Supabase or the code. Asks for confirmation first.

$Root = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $Root "data"
$Folders = "uploads", "previews", "outputs", "temp", "logs", "db"

$answer = Read-Host "Delete everything inside data\($($Folders -join ', '))? Type YES to confirm"
if ($answer -ne "YES") { Write-Host "Cancelled."; exit 0 }

foreach ($f in $Folders) {
    $p = Join-Path $Data $f
    if (Test-Path $p) { Get-ChildItem $p -Force | Remove-Item -Recurse -Force }
    else { New-Item -ItemType Directory -Path $p | Out-Null }
}
Write-Host "data\ cleared."
