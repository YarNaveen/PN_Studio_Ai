# Troubleshooting

> Real problems we hit while building, and their fixes. Logs: `data/logs/` (every line has the job id).
> API errors show a `Reference: <id>` — search that id in the log (`X-Request-ID` header).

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

## WanGP: `init: OSError: [WinError 4551] An Application Control policy has blocked this file`
WanGP's own VRAM allocator DLL (`mmgp/allocator/vmm_alloc_*.dll`) is unsigned. We start WanGP with
`--vram-allocator default` (PyTorch's allocator) — see `wangp.extra_cli_args` in `config/settings.yaml`.
The same block hit `soxr` (audio resampling): `wangp_runner.py` replaces it with a stub (not needed for image-to-video).

**`DLL load failed while importing _torchaudio`** (seen 2026-12-22: Windows started blocking a file it had
allowed for days). WanGP's audio / TTS model handlers import `torchaudio` at start-up. `wangp_runner.py` now
puts a stand-in package in its place when it can't load (`_BlockedModule`): our video models never use audio,
and any real use raises a clear error. No change to the security policy.

## SadTalker (talking photo) falls back to "still photo + voice"
The real reason is in `data/logs/` ("SadTalker failed (code ...)"). Problems we hit and fixed in
`scripts/setup_sadtalker.py` (re-run `python scripts/setup_sadtalker.py --patch` after any reinstall):
- `WinError 4551 ... caffe2_nvrtc.dll` (App Control): torch 2.4.1 cu121 is blocked; we use the same
  torch as WanGP (2.10.0 cu130), whose DLLs are allowed.
- `soxr_ext` blocked by App Control: a stand-in `engine/SadTalker/soxr.py`; we always send 16 kHz wav.
- `np.float` / ragged-array errors and `torchvision...functional_tensor`: old code vs new numpy /
  torchvision, patched in place.
- `pip ... from versions: none` with SSL errors: old pip in a new venv; use `--use-feature=truststore`.

## WanGP: model download fails with an SSL error
Same HTTPS inspection as pip. `wangp_runner.py` calls `truststore.inject_into_ssl()`; `setup_engine.ps1` installs truststore
into WanGP's venv. If you reinstalled WanGP, run `.\engine\Wan2GP\venv\Scripts\python -m pip install truststore`.

## AI clips are slow (~2–3 min each on the RTX 3050)
Normal for now: denoising is ~17 s, the rest is moving weights between disk/RAM/VRAM (6 GB card). The worker keeps one
WanGP process warm (`wangp.persistent: true`) and stops it after `idle_shutdown_s` to free VRAM/RAM.
Clips that keep failing fall back to Ken Burns automatically — the film still finishes.

## A photo was not animated with AI ("no clear face to verify")
By design (docs/SAFETY.md): AI motion is only used when the face check can confirm the face stayed the same.
Cartoons, side faces, tiny faces or sunglasses → gentle Ken Burns instead.

## `npm install` / `npm ci`: `UNABLE_TO_GET_ISSUER_CERT_LOCALLY`
HTTPS inspection again. Let Node use the Windows certificates: `$env:NODE_USE_SYSTEM_CA = "1"` then retry
(`setup_web.ps1` does this).

## Code change not picked up by the API
uvicorn `--reload` sometimes misses edits on Windows. Stop the API window (Ctrl+C) and start it again.
The worker never reloads — restart it after backend changes.

## Worker crashed with `DuplicateColumn` on start
Old versions raced with the API adding a new DB column. Fixed (`add_missing_columns` tolerates it) — just restart the worker.

## `429 Too many requests`
Per-IP limits (login 10/min, register 5 per 10 min, uploads/actions 20/min). Wait a minute. For local load tests set
`api.rate_limits: false` in `config/settings.yaml`.

## `413 Upload is too big`
Total upload is capped at photos × MB per photo (`uploads` in `config/settings.yaml`). Resize big phone photos or send fewer.

## Hindi text shows boxes or broken letters
Posters/videos draw text with FFmpeg + HarfBuzz. Fonts come from `assets/fonts/` first, then system fonts
(`backend/pn_studio/engines/fonts.py`). On Linux/Docker install a Devanagari font (`fonts-noto-core`) or drop
`NotoSansDevanagari-Regular.ttf` into `assets/fonts/`. Pillow alone cannot shape Hindi — keep text drawing in FFmpeg.
