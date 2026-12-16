# Troubleshooting

> Grows as we hit real problems. Full pass in Phase 9.

## Windows App Control blocked a program
Symptom: "This app has been blocked by your system administrator" / "Your organization used App Control…".
Fix: install the tool from a signed source instead — `winget install <id>`, `pip`, or `conda`. Tell Claude which file was blocked.

## `ffmpeg` not found
Install: `winget install Gyan.FFmpeg`, then **close and reopen** the terminal / VS Code so PATH updates. Check: `ffmpeg -version`.

## `conda` not found
Install: `winget install Anaconda.Miniconda3`, then run `conda init powershell` once and reopen the terminal.

## CUDA out of memory
The app retries automatically with a lower preset (`config/quality_presets.yaml`). Also: close Chrome/games, make sure no other GPU job is running, check `nvidia-smi`.

## Slow generation
Charger plugged in · Windows power mode "Best performance" · laptop on a hard surface / cooling pad · close heavy apps.

## Port already in use
PowerShell: `Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess` → stop that process, or change the port in `config/settings.yaml`.

## `git push` asks for login / fails
Git Credential Manager opens a browser to sign in to GitHub. If it doesn't, run `git credential-manager github login`.

## pip: `SSL: CERTIFICATE_VERIFY_FAILED`
Your network inspects HTTPS. Use the Windows certificate store: `python -m pip install --use-feature=truststore ...`
(pip 24.2+ does this by default — `setup_backend.ps1` upgrades pip first). Never disable SSL verification.

## `DLL load failed ... An Application Control policy has blocked this file`
App Control blocked an unsigned compiled Python file. For SQLAlchemy, `setup_backend.ps1` reinstalls it as pure Python.
For another package: tell Claude the package name — usually there is a pure-Python option.

## `mypy.exe` / other `.exe` in `.venv\Scripts` gives "Permission denied"
Run it through Python instead: `.\.venv\Scripts\python -m mypy backend/pn_studio`.

## Conda / Miniforge installer fails with exit code 2
Your user folder has a space (`C:\Users\NFC User`). We use a plain Python venv instead (no conda needed).

## `/health` shows `"db": {"ok": false, "kind": "postgres"}`
1. Supabase free projects pause after 7 days idle → open the Supabase dashboard and click **Restore/Resume**.
2. Check `DATABASE_URL` in `.env`: must be the **Session pooler** URI, start with `postgresql+psycopg://`, and contain your DB password.
3. Details are in `data/logs/pn_studio.log`.

## `.\scripts\something.ps1` does nothing / "running scripts is disabled on this system"
Windows blocks `.ps1` scripts by default on this laptop (execution policy = Restricted). Run them like this instead
(only for that one run, does not change any Windows setting):
`powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1`
Or start the API directly: `.\.venv\Scripts\python -m uvicorn pn_studio.main:app --app-dir backend --port 8000`
