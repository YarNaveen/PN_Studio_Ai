# Roadmap

Checkboxes here are the **source of truth** for progress. Tick only when done and verified.

## Phase 0 – Foundation
- [x] Save blueprint into repo (CLAUDE.md + docs/)
- [x] Create `.claude/commands/` (status, next-phase, fix, review, docs-sync)
- [x] Verify GPU with `nvidia-smi` (RTX 3050 6 GB, driver 610.91)
- [x] `scripts/check_system.py` (GPU, VRAM, driver/CUDA, RAM, disk, ffmpeg, git, node, Python 3.11, .env)
- [x] Install missing tools via winget: FFmpeg 9.1, Python 3.11.9 (Miniforge failed → venv instead, see DECISIONS #15)
- [x] `git init`, connect remote, set git identity
- [x] Full folder skeleton (README.md in empty folders)
- [x] `.gitignore`, `.gitattributes`, `.editorconfig`, `.env.example`
- [x] `config/settings.yaml`, `config/quality_presets.yaml`
- [x] Remaining docs filled (API, DATA_MODEL, etc. marked "planned" until their phases)
- [x] README.md, LICENSE (proprietary, all rights reserved)
- [x] Python 3.11 venv `.venv` + `scripts/setup_backend.ps1` (incl. App Control + HTTPS-inspection workarounds)
- [x] `backend/pyproject.toml` (deps, ruff, pytest, mypy config)
- [x] `.pre-commit-config.yaml` (ruff, whitespace, large-file + private-key + .env guard)
- [x] `.github/workflows/ci.yml` (lint + mypy + tests, no GPU), issue + PR templates
- [x] FastAPI app with `GET /api/v1/health` (app, DB, GPU) + tests
- [x] Supabase Postgres support via `DATABASE_URL` (SQLite fallback for offline + tests)
- [x] Supabase connection verified (project cqkijgbfvoomnwhebhdq, `/health` shows postgres ok)
- [x] First commit and push to GitHub (branch `phase-0-foundation`)

## Phase 1 – Template video engine (non-AI) ✅
- [x] `engines/template_ffmpeg.py`: Ken Burns zoom/pan (zoom-in, pan, zoom-out rotation; 2x source to avoid jitter)
- [x] Crossfades / transitions (per-style xfade list)
- [x] Blurred-background fit for mixed portrait/landscape photos (`engines/photo_prep.py`)
- [x] Title and outro cards
- [x] Text with Devanagari (Hindi) support (FFmpeg drawtext + HarfBuzz; Nirmala UI on Windows, Noto on Linux)
- [x] Colour grades (FFmpeg filters per style)
- [x] Overlays: petals, sparkles, confetti, dust, bokeh, diyas (self-made with Pillow, cached)
- [x] Watermark
- [x] Music with fades + loudness normalisation; original synthesised tracks per mood; silent fallback
- [x] Styles: Romantic, Festive, Memories (+ Elegant, Tribute)
- [x] Aspect ratios 9:16, 16:9, 1:1; any duration (15/30/60/90 s)
- [x] `scripts/make_sample_photos.py` (no real people)
- [x] CLI: `python -m pn_studio.cli reel ...`
- [x] Tests with sample images (CI installs FFmpeg + Noto fonts)

## Phase 2 – Local AI engine setup
- [x] Read WanGP README/INSTALLATION docs
- [x] `scripts/setup_engine.ps1`: clone WanGP into `engine/`, own env, matching PyTorch/CUDA
- [x] Choose lowest-VRAM profile + smallest i2v model for 6 GB
- [x] Manual test: 1 photo → AI clip on the GPU (via our runner, not the UI): 3.4 s, 190 s, 1.9 GB VRAM peak
- [x] Record time + VRAM in PROGRESS and DECISIONS

## Phase 3 – Engine layer
- [x] `engines/base.py` interfaces (VideoEngine, ImageEngine, TTSEngine, TemplateEngine)
- [x] `engines/local_wangp.py` (CLI/API/batch per WanGP docs, else subprocess; timeouts; logs)
- [x] `engines/mock_engine.py`
- [x] `engines/cloud_provider.py` stub (disabled)
- [x] `safety/face_check.py` (face-embedding similarity)
- [x] Retries (new seed, max 2) + Ken Burns fallback
- [x] ModelRun logging (saved to `pn_model_runs` by the worker)
- [x] OOM catch → retry with lower preset
- [x] CLI test + unit tests

## Phase 4 – Pipeline
- [x] Occasion recipes (YAML) for all 11 occasions
- [x] `pipeline/prompts.py`
- [x] Preview flow (A/B, template-only, 480p, watermarked)
- [x] Final flow (AI clips → face check → assemble → 720p → intro/outro)
- [x] `pipeline/assembler.py`
- [x] Progress updates
- [x] CLI to run a full job without the API
- [x] Tests (mock engine)

## Phase 5 – Backend API + DB + queue + worker
- [x] SQLModel models (User, Job, Asset, Render, ModelRun, CreditLedger stub)
- [x] All `/api/v1` endpoints (see docs/API.md)
- [x] Upload validation (limits, formats, auto-rotate, convert to jpg, strip GPS)
- [x] Path-traversal-safe file serving
- [x] API key auth (`X-API-Key`)
- [x] DB-backed queue + worker (one job at a time)
- [x] Cleanup job (auto-delete after N days)
- [x] `scripts/start_dev.ps1`
- [x] Tests (mock engine)

## Phase 6 – Web studio
- [x] Vite + React + TS + Tailwind app; brand proposed (peacock/marigold, Mukta) — owner can change
- [x] Create wizard (occasion → photos → text → format → consent)
- [x] Preview page (A/B, max 2 rounds)
- [x] Result page (player, download, share placeholders, "AI-generated" label)
- [x] My Videos, Admin pages
- [x] Progress polling
- [x] Tag `v0.1.0`

## Phase 7 – Posters & voice
- [x] Greeting posters (Pillow picture + FFmpeg text for correct Hindi; no image model — 6 GB VRAM is kept for video)
- [x] Local TTS voice-over (English + Hindi, Piper on CPU, music ducked)
- [x] Add to recipes (voice line = recipe title + names + outro; card from the recipe title)

## Phase 8 – Accounts & credits (no real payments)
- [x] User accounts (email+password, scrypt + JWT; OTP later)
- [x] Credit wallet: reserve / spend / release / refund
- [x] Mock "buy credits" (Razorpay later)
- [x] Free-tier limits (watermark, no AI, N films/day)
- [x] Admin page updates

## Phase 9 – Hardening
- [x] Error handling everywhere
- [x] Rate limits
- [x] Full service test coverage
- [x] GPU performance tuning
- [x] TROUBLESHOOTING.md complete
- [x] `/review` pass

## Phase 10 – Deployment prep
- [x] Dockerfiles + docker-compose (backend, GPU worker, web, nginx)
- [ ] Linux GPU server guide
- [ ] Postgres + Redis + S3/R2 switches via config
- [ ] M&M mobile app integration guide
- [ ] Optional cloud premium engine plug-in design

Pro Studio plan (docs/PRO_STUDIO_PLAN.md):

## Phase 11 – Pro generation modes
- [x] Text to video + photo to video (cinematic mode), 12 camera moves, 7 film looks, cinema bars
- [x] Story director: one-line idea -> 4-5 planned shots ("Write my shots")
- [x] Quality: Fast / HD 720p (default) / Best 1080p 48 fps (RIFE)
- [ ] Variations (2-4 takes of a shot, pick the best)
- [ ] Bigger models per tier: LTX-2 with sound (needs ~35 GB disk), Wan2.2 14B (gpu24)

## Phase 12 – Story, audio, finishing
- [x] Talking photo (SadTalker): typed message in 9 languages or own recording, face check + fallback
- [ ] Better lip-sync on videos (MuseTalk)
- [ ] Prompt enhancer (Ollama, local) · storyboard page · automatic quality check / re-takes
- [ ] Songs with Indian-language singing (ACE-Step, gpu24)

## Phase 13 – Pro Studio UI
- [x] Dark studio UI, Cinematic page, Talking photo page
- [ ] Storyboard, side-by-side takes, history per project

## Phase 14 – Benchmarks + GPU tiers
- [x] Model licences + fit recorded (docs/MODELS.md)
- [ ] docs/BENCHMARKS.md: same prompts on laptop / gpu24 / gpu80

## Phase 15 – Launch readiness
- [ ] Licence re-check (Hindi voice, LatentSync, LTX-2 revenue cap), region switch for Hunyuan (India only)
