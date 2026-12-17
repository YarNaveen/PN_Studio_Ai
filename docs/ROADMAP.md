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

## Phase 1 – Template video engine (non-AI)
- [ ] `engines/template_ffmpeg.py`: Ken Burns zoom/pan
- [ ] Crossfades / transitions
- [ ] Blurred-background fit for mixed portrait/landscape photos
- [ ] Title and outro cards
- [ ] Text with Devanagari (Hindi) support
- [ ] Colour grades (LUTs / FFmpeg filters)
- [ ] Overlays (petals, sparkles, diyas, confetti)
- [ ] Watermark
- [ ] Music with fades + loudness normalisation; silent-track fallback
- [ ] 3 styles: Romantic, Festive, Memories
- [ ] Aspect ratios 9:16, 16:9, 1:1; durations 15/30/60/90 s
- [ ] `scripts/make_sample_photos.py` (no real people)
- [ ] CLI to build a reel from a folder of photos
- [ ] Tests with sample images

## Phase 2 – Local AI engine setup
- [ ] Read WanGP README/INSTALLATION docs
- [ ] `scripts/setup_engine.ps1`: clone WanGP into `engine/`, own env, matching PyTorch/CUDA
- [ ] Choose lowest-VRAM profile + smallest i2v model for 6 GB
- [ ] Manual test: 1 photo → 5 s 480p clip via WanGP UI
- [ ] Record time + VRAM in PROGRESS and DECISIONS

## Phase 3 – Engine layer
- [ ] `engines/base.py` interfaces (VideoEngine, ImageEngine, TTSEngine, TemplateEngine)
- [ ] `engines/local_wangp.py` (CLI/API/batch per WanGP docs, else subprocess; timeouts; logs)
- [ ] `engines/mock_engine.py`
- [ ] `engines/cloud_provider.py` stub (disabled)
- [ ] `safety/face_check.py` (face-embedding similarity)
- [ ] Retries (new seed, max 2) + Ken Burns fallback
- [ ] ModelRun logging
- [ ] OOM catch → retry with lower preset
- [ ] CLI test + unit tests

## Phase 4 – Pipeline
- [ ] Occasion recipes (YAML) for all 11 occasions
- [ ] `pipeline/prompts.py`
- [ ] Preview flow (A/B, template-only, 480p, watermarked)
- [ ] Final flow (AI clips → face check → assemble → 720p → intro/outro)
- [ ] `pipeline/assembler.py`
- [ ] Progress updates
- [ ] CLI to run a full job without the API
- [ ] Tests (mock engine)

## Phase 5 – Backend API + DB + queue + worker
- [ ] SQLModel models (User, Job, Asset, Render, ModelRun, CreditLedger stub)
- [ ] All `/api/v1` endpoints (see docs/API.md)
- [ ] Upload validation (limits, formats, auto-rotate, convert to jpg, strip GPS)
- [ ] Path-traversal-safe file serving
- [ ] API key auth (`X-API-Key`)
- [ ] DB-backed queue + worker (one job at a time)
- [ ] Cleanup job (auto-delete after N days)
- [ ] `scripts/start_dev.ps1`
- [ ] Tests (mock engine)

## Phase 6 – Web studio
- [ ] Vite + React + TS + Tailwind app; brand confirmed with owner
- [ ] Create wizard (occasion → photos → text → format → consent)
- [ ] Preview page (A/B, max 2 rounds)
- [ ] Result page (player, download, share placeholders, "AI-generated" label)
- [ ] My Videos, Admin pages
- [ ] Progress polling
- [ ] Tag `v0.1.0`

## Phase 7 – Posters & voice
- [ ] Greeting posters (local image model if VRAM allows, else Pillow)
- [ ] Local TTS voice-over (English + Hindi)
- [ ] Add to recipes

## Phase 8 – Accounts & credits (no real payments)
- [ ] User accounts (email+password; OTP later)
- [ ] Credit wallet: reserve / spend / release / refund
- [ ] Mock "buy credits" (Razorpay later)
- [ ] Free-tier limits
- [ ] Admin page updates

## Phase 9 – Hardening
- [ ] Error handling everywhere
- [ ] Rate limits
- [ ] Full service test coverage
- [ ] GPU performance tuning
- [ ] TROUBLESHOOTING.md complete
- [ ] `/review` pass

## Phase 10 – Deployment prep
- [ ] Dockerfiles + docker-compose (backend, GPU worker, web, nginx)
- [ ] Linux GPU server guide
- [ ] Postgres + Redis + S3/R2 switches via config
- [ ] M&M mobile app integration guide
- [ ] Optional cloud premium engine plug-in design
