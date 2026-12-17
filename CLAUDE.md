# CLAUDE.md — PN Studio AI

Read this first in every session. Full detail lives in `docs/` — this file is the short version.

## Mission
**PN Studio AI** is a self-hosted AI video generator and the AI engine of the family app
**"Moments & Memories" (M&M)**. Users upload real family photos + pick an occasion
(Anniversary, Wedding, Birthday, Diwali, Christmas, Eid, Raksha Bandhan, Baby's First Year,
Memorial, Friendship, General). We produce short videos (10–15 s), reels (30 s, 9:16),
memory films (60–90 s), posters/cards, and later talking photos / voice messages.

- **Faces stay real.** Never swap/change faces. AI only adds gentle motion, scenes, effects, music, text.
- **FREE OF COST — always.** Every tool/service must be free (open source or free tier). No paid AI APIs in the core.
  Open-source models (WanGP) + FFmpeg on our own hardware.
  A cloud engine may be plugged in later as an OPTIONAL premium engine (disabled by default).
- **Business model (later):** free = template videos with watermark; paid = credits for AI videos.
  Users see 2 cheap previews (A/B) first; only the chosen one is rendered in full.
- Target: Indian families first (Hindi + English), then global.

## Golden rules (short form — full list in docs/BLUEPRINT.md §3)
1. One phase at a time: plan → build → run + test → update docs → commit/push → short "How to test" summary.
   **Owner (2026-12-17): build ALL phases without waiting for OK.** Only stop when the owner must sign in somewhere (give the link).
2. Explain every terminal command in one line. PowerShell syntax for the user. Never delete outside the project. Ask before system-wide installs.
3. Simple readable code, comments, type hints, small files. Keep swap-able interfaces (engines, storage, queue, payments).
4. Config not hard-coding: `config/settings.yaml` + `.env` (secrets). Keep `.env.example` current.
5. **PUBLIC repo:** never commit secrets, model weights, user photos, generated media, DBs, logs. Check `git status` before every commit. Strip EXIF GPS.
6. Faces: user photo = first frame of AI clips; face-similarity check; fall back to Ken Burns if a face drifts.
7. Tests for every module; tests never need the GPU (mock engine). GPU tests marked `@pytest.mark.gpu`.
8. Logs in `data/logs/` with job id on every line. Friendly user errors, detailed log errors.
9. Ask the owner when a decision is really theirs — always offer a recommended default.
10. Keep docs true: ROADMAP checkboxes, PROGRESS log, DECISIONS log must match reality.

## Machine (verified 2026-12-16)
- HP Victus 15, Windows 11 Home, i5-14450HX, 24 GB RAM.
- **GPU: RTX 3050 6 GB Laptop, driver 610.91.** Only ONE GPU job at a time. Dev defaults: 480p, 5 s clips, low steps.
- Windows "App Control for Business" is enforced — it blocks some unsigned files (e.g. SQLAlchemy `.pyd`, `mypy.exe`
  launcher → use `python -m mypy`). Workarounds live in `scripts/setup_backend.ps1`.
- Network inspects HTTPS: pip needs `--use-feature=truststore` (pip ≥ 24.2 does it by default).
- User folder has a space (`C:\Users\NFC User`) — some installers (conda) fail on that.
- Code must run on Windows (dev) AND Linux (prod, Docker): `pathlib`, no Windows-only libs in core.

## Tech stack (see docs/DECISIONS.md)
WanGP (Wan/LTX i2v, own env) · FFmpeg 9.1 · Pillow · Python 3.11 + FastAPI + Pydantic v2 ·
**Supabase Postgres (free tier)** via SQLModel (SQLite fallback for offline/tests) · DB queue + 1 worker → Redis later ·
local `data/` storage (Supabase Storage free = 1 GB, too small) · React + Vite + TS + Tailwind ·
Python **venv `.venv`** (not conda) · ruff, pytest, mypy, ESLint/Prettier, pre-commit · GitHub Actions CI.

Supabase project: `cqkijgbfvoomnwhebhdq` (account naveenymsd, West EU, pooler `aws-1-eu-west-1`) — use the **Session pooler** URL in `.env` `DATABASE_URL`.

## Folder map
```
CLAUDE.md  README.md  .env.example  .gitignore
.claude/commands/   status, next-phase, fix, review, docs-sync
config/             settings.yaml, quality_presets.yaml
docs/               BLUEPRINT (full spec), ROADMAP, PROGRESS, DECISIONS, ARCHITECTURE, API,
                    DATA_MODEL, PIPELINE, SAFETY, DEPLOYMENT, TROUBLESHOOTING, GLOSSARY
scripts/            check_system.py, setup_*.ps1, start_dev.ps1, reset_data.ps1, make_sample_photos.py
engine/             WanGP clone (git-ignored)
backend/pn_studio/  core/ db/ api/v1/ schemas/ services/ engines/ pipeline/ safety/ worker.py
backend/tests/
web/src/            pages/ components/ api/ types/ styles/
assets/             music/ fonts/ overlays/ luts/ brand/
data/               git-ignored: uploads/ previews/ outputs/ temp/ logs/ db/
docker/             later
```

## Current phase
**Phases 0–9 ✅:** template engine, WanGP AI engine (GPU-tested, warm server), pipeline, API + Supabase + worker,
web studio, voice + greeting cards, accounts + credits (mock purchases), hardening. Next: Phase 10 (deployment prep).
See `docs/ROADMAP.md` and `docs/PROGRESS.md`.

## How to resume a session
1. Read this file, `docs/ROADMAP.md`, `docs/PROGRESS.md`, and run `git status` + `git log -10`.
2. Use `/status` to summarise, `/next-phase` to continue.
3. At session end: update `docs/PROGRESS.md` and commit.

## Git
- Remote: https://github.com/YarNaveen/PN_Studio_Ai.git (PUBLIC).
- `main` always works. Branch per phase: `phase-N-short-name`. Conventional Commits. Merge after owner confirms. Tag `v0.1.0` after Phase 6.

## Talking to the owner
Short, simple English, bullets. End each phase with: ✅ built · 🧪 how to test (copy-paste commands) · ⚠️ known limits · ➡️ next.
