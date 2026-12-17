# Progress Log

Newest entry on top. Each entry: date, what was done, what's next, open issues.

---

## 2026-12-17 — Best quality, talking photo, open-source model check (owner request)

**Done**
- Cinematic "Best" quality: 720p AI + RIFE smooth motion -> **1920x1080, 48 fps** (`data/outputs/cinematic_best_test/`).
  HD (720p) stays the default; Fast for quick tries. Story director turns one line ("wedding in India with people
  celebrating") into 4-5 different shots: crowd, procession, ritual, close-up, finale.
- Checked the 8 tools the owner listed (licence + does it fit our laptop): `docs/MODELS.md`.
- **Talking photo** (new page `/talking`, API `POST /api/v1/talking`, CLI `talk`): SadTalker installed in
  `engine/SadTalker` with its own venv (`python scripts/setup_sadtalker.py`).
- FlashVSR upscaler tested -> not possible on this laptop; removed (3.3 GB back).

**Open**
- LTX-2 (video with sound) needs ~35 GB; C: has ~20 GB free. Needs a second disk or the cloud GPU tier.
- MuseTalk (better lip-sync on videos): next; needs mmcv built on Windows.
- Hunyuan/FramePack: India-only switch, later.

---

## 2026-12-17 — Languages + new dark studio UI (owner request)

**Done**
- Titles, voice-over and greeting cards in 9 languages: English, हिन्दी, తెలుగు, தமிழ், ಕನ್ನಡ, മലയാളം, मराठी, ગુજરાતી, বাংলা
  (+ "with English"). Free Piper voices; correct script fonts. Demo: `data/outputs/demo_telugu/` (film, card, Telugu voice).
- Web studio redesigned (dark, warm glow, sidebar, central create box that guesses the occasion from your words,
  occasion cards in the chosen language). Text to video / Storyboard shown as "Soon".
- Phase 10 part 1 (Docker files) committed; Linux guide + M&M guide still to write.

**Open**
- Native speakers should review the translations (pipeline/recipes/translations.yaml).
- Sung songs in Indian languages: not yet (see DECISIONS #57). Owner can add royalty-free tracks to assets/music/<mood>/.

---

## 2026-12-17 — Phase 9: Hardening

**Done**
- API: per-IP rate limits (login 10/min, register 5/10 min, uploads+actions 20/min), `X-Request-ID`, security headers,
  413 for too-big uploads, friendly 500 with a reference id (`api/middleware.py`). Switch: `api.rate_limits`.
- GPU: persistent WanGP server (`wangp_runner.py --serve`, `WanGPServer`): crash → restart, timeout → kill, idle → stop.
  Measured 156 s first clip, 128 s next clip. Fixed App Control blocking WanGP's new allocator DLL (`--vram-allocator default`).
- Tests: WanGP server protocol (fake runner), rate limits/headers/413, registry, CLI. 80%+ coverage (`pytest --cov`);
  uncovered code needs real models (face check, Piper, WanGP runner) → covered by `@pytest.mark.gpu`/manual runs.
- TROUBLESHOOTING.md: all real problems so far.

**Next**
- Phase 10: Docker + Linux GPU guide, config switches, M&M integration guide.

---

## 2026-12-17 — Phase 8 built: accounts + credits (mock payments)

**Done**
- Sign up / log in (email + password), private jobs, 20 free credits, 5 films a day.
- Choosing a preview: "With AI motion, 10 credits" or "Free version" (photo motion + watermark). Credits come back if AI motion wasn't possible, the film failed or was cancelled.
- Mock "buy credits" page (test mode, no money). Admin stats show users + credits.
- 66 tests; checked live on Supabase (register → 20 credits → mock buy → 70; other user's job → 404).
- Note: a test account `tester+phase8@example.com` exists in Supabase from this check.

---

## 2026-12-17 — Phase 7 built: voice-over + greeting cards

**Done**
- Spoken greeting (optional): Piper TTS, English + Hindi (or both: Hindi, pause, English), music ducks under the voice. Voices download once (~60 MB each).
- Greeting card PNG (1080x1350) with every final film: photo + title/names in English or Hindi.
- Web: "Add a spoken greeting" option; card shown with a download link. API: `voiceover` form field, `poster` in job.
- 55 tests; real Piper film made from the CLI (`--voice`).
- Fixed: API + worker adding the same new column at the same moment (now safe).

**Open**
- Hindi voice licence is non-commercial (fine while free) — must change before paid launch (DECISIONS #45).

---

## 2026-12-17 — Phase 2 done: first real AI clip on the RTX 3050

**Done**
- `setup_engine.ps1` (clone, own venv, torch CUDA 13, requirements with auto-skip of broken downloads, truststore).
- Models (~14 GB) downloaded free from Hugging Face, no login. Disk now ~45 GB free.
- Real clip: 1 photo → 3.4 s clip in **190 s**, **1.9 GB VRAM peak**.
- Fixed on the way: HTTPS inspection for model downloads (truststore), App Control blocking the `soxr` audio DLL (placeholder module).

**Safety finding → fix**
- The test clip invented a hand reaching in and changed the cartoon face. Now: AI only for photos with a clearly detectable face (others keep photo motion), stronger "nothing new enters the frame" prompt, face check on the worst frame.

**Still to try (owner)**
- A real family photo with a clear face, through the web studio, to see the face check pass/fail on real people (we never use real people's photos in tests).

---

## 2026-12-17 — Phase 6 built: web studio

**Done**
- `web/`: Home, Make a film (5 steps: occasion, photos, words, length/shape, permission), job page (progress → A/B previews with "Show me two different styles" → film with download, copy link, AI-generated label), My videos, Admin.
- Polls the job every 2 s while it's working. English + Hindi side by side (Mukta font).
- `setup_web.ps1`, `start_dev.ps1` now opens worker + web + API. CI has a web job (ESLint, Prettier, tsc, build).
- Checked: build + lint clean; Vite proxy serves real Supabase jobs.

**Known limits**
- Could not screenshot the pages from here (browser tool can't open local addresses) — owner please look at http://localhost:5173.

---

## 2026-12-17 — Phase 5 built: API + database + queue + worker

**Done**
- Tables `pn_users, pn_jobs, pn_assets, pn_renders, pn_model_runs, pn_credit_ledger` created in **Supabase** (RLS on, no public access).
- Endpoints: `/health` (real queue length), `/templates`, `/jobs` (upload, list, get), `/preview`, `/reject`, `/choose`, `/cancel`, `/files` (signed links), `/admin/stats`.
- Uploads: real format check, upright, JPEG, **all metadata/GPS removed**, size/count limits, consent required.
- Worker `python -m pn_studio.worker` (one job at a time, crash recovery, cancel, friendly errors, hourly cleanup of old files).
- `start_dev.ps1` starts worker + API (`-Mock` for the fake AI engine).
- End-to-end on Supabase with the mock engine: 3 photos → A/B previews (~15 s) → choose B → 720x1280 15 s final.
- 50 tests pass (SQLite now checks foreign keys like Postgres); ruff + mypy clean.

**Fixed**
- Postgres foreign-key order (ModelRun before Render) — SQLite tests missed it; now SQLite enforces FKs too.

---

## 2026-12-17 — Phases 3 + 4 built (engine layer + pipeline); Phase 2 in progress

**Done**
- Engine layer: `local_wangp` (WanGP subprocess runner, timeouts, OOM → lighter preset), `mock_engine`, `cloud_provider` stub (disabled), `ai_clip` (face check, retry with new seed, Ken Burns fallback).
- Face check: OpenCV YuNet + SFace, threshold 0.45 (models auto-download, ~39 MB).
- Pipeline: 11 occasion recipes (EN + HI), safe motion prompts, A/B previews (template-only), final video (AI clips + face check + 720p), progress callbacks.
- CLI: `python -m pn_studio.cli job --stage preview|final ...`.
- 36 tests pass (mock engine, no GPU); ruff + mypy clean.
- WanGP cloned into `engine/Wan2GP` with its own venv; torch 2.10 + CUDA 13 works on the RTX 3050.

**Open issues**
- WanGP `pip install -r requirements.txt` breaks on this network (proxy corrupts some downloads: `InvalidChunkLength`). Installing with auto-skip of the broken package (`mcp`, not needed by us).
- Real GPU clip test (time + VRAM) still to do.

---

## 2026-12-17 — Phase 1 built: template video engine

**Done**
- Template engine (FFmpeg): Ken Burns, crossfades, blurred-background fit, title/outro cards (English + Hindi), 5 styles, 6 overlays, watermark, music + loudnorm.
- CLI `python -m pn_studio.cli reel` and `samples`. 6 style/aspect/overlay combos rendered OK.
- 15 s 9:16 480p reel renders in ~13 s on the laptop (CPU only, GPU untouched).
- 16 tests pass; ruff + mypy clean; CI now installs FFmpeg + Noto fonts.

**Known limits**
- Synthesised music is simple; add real royalty-free tracks to `assets/music/<mood>/` for nicer sound.

---

## 2026-12-17 — Session 2: Supabase connected

**Done**
- Owner created a new free Supabase account/project `cqkijgbfvoomnwhebhdq` (West EU) — DECISIONS #22.
- `scripts/set_db_password.py` now works with any project (paste pooler string, or Enter for default); owner saved the password locally.
- `/api/v1/health` → `"db":{"ok":true,"kind":"postgres"}` with the RTX 3050 reported. Phase 0 checklist complete.
- Found: `.ps1` scripts are blocked by default → run with `powershell -ExecutionPolicy Bypass -File ...` (in README + TROUBLESHOOTING).
- Found: pasting into the hidden password prompt in the VS Code terminal can drop characters → type it by hand.

**Next**
- Owner confirms Phase 0 → merge `phase-0-foundation` into `main` → plan Phase 1.

---

## 2026-12-16 — Session 1b: Phase 0 built

**Done**
- Owner OK'd Phase 0, chose **Supabase** (free tier) for the backend DB, and set the **free-of-cost rule**.
- Installed via winget: **FFmpeg 9.1**, **Python 3.11.9**. Miniforge failed 3x (installer exit code 2) → switched to a Python venv (DECISIONS #15).
- Git repo on branch `phase-0-foundation`, remote = GitHub `YarNaveen/PN_Studio_Ai`.
- Folder skeleton, `.gitignore` (secrets/media/DB/logs/models blocked), configs, LICENSE (proprietary), README.
- Backend: FastAPI app, `GET /api/v1/health` (app + DB + GPU), config (yaml + .env), logging with job id, DB engine for Supabase Postgres with SQLite fallback.
- `scripts/check_system.py`, `setup_backend.ps1`, `start_dev.ps1`, `reset_data.ps1` (+ stubs for later phases).
- Quality: pre-commit hooks, CI (ruff + mypy + pytest on Ubuntu), issue/PR templates.
- Results: **9 tests pass** (+1 GPU test passes on the laptop), ruff clean, mypy clean. `/health` returns the RTX 3050 with 6144 MB.

**Problems found + fixed**
- HTTPS inspection on this network → pip SSL errors → use Windows cert store (`truststore`).
- App Control blocked SQLAlchemy `.pyd` files → reinstall SQLAlchemy as pure Python (in setup script).
- App Control blocks the `mypy.exe` launcher → use `python -m mypy`.

**Next**
- Owner adds Supabase `DATABASE_URL` to `.env` → verify `/health` shows `"kind":"postgres","ok":true`.
- Merge `phase-0-foundation` → `main` after owner confirms. Then Phase 1.

**Open issues**
- Disk C: ~60 GB free (100 GB+ recommended before Phase 2).
- Supabase free projects **pause after 7 days without activity** — un-pause from the dashboard if `/health` shows db not ok.

---

## 2026-12-16 — Session 1: Blueprint saved

**Done**
- Saved the master blueprint into the repo: `CLAUDE.md`, `docs/BLUEPRINT.md` and all other docs (some are placeholders until their phase).
- Created Claude Code commands in `.claude/commands/`: `/status`, `/next-phase`, `/fix`, `/review`, `/docs-sync`.
- Quick machine check:
  - GPU: **NVIDIA GeForce RTX 3050 6GB Laptop GPU**, 6144 MiB VRAM, driver 610.91, CUDA UMD 13.3
  - Git 2.54.0 ✅ · Node.js ✅ · Python 3.12.10 (system) ✅
  - **Missing:** conda (Miniconda), FFmpeg
  - Disk C: 62 GB free (blueprint recommends 100 GB+)

**Next**
- Owner approves the Phase 0 plan → build Phase 0.

**Open issues**
- Only ~62 GB free on C:. WanGP + models + env can take 30–60 GB. Consider freeing space or using another drive for `engine/`.
- Folder is `C:\PN_Studio` (not a git repo yet). Remote: https://github.com/YarNaveen/PN_Studio_Ai.git
- LICENSE choice pending (default: proprietary "All rights reserved").
