# PN Studio AI — MASTER BLUEPRINT PROMPT for Claude Code (VS Code)

HOW TO USE (read this part yourself, do not paste it)
1. VS Code → File → Open Folder → pick an empty folder on a drive with 100 GB+ free (e.g. D:\Projects).
2. Ctrl+Shift+P → "Claude Code: Open in New Tab".
3. Copy EVERYTHING below the line "=== PASTE FROM HERE ===" to the end of the file and paste it into Claude Code. Press Enter.
4. Claude will first save this whole blueprint into the repo (CLAUDE.md + docs/), then build Phase 0 and STOP.
5. After testing each phase, type:  `Phase X works. Continue.`
   If something breaks, paste the full error and type:  `Fix this.`
6. Starting a NEW chat/session later? Just type:  `/status`  then  `/next-phase`
   (Claude re-reads CLAUDE.md and docs/PROGRESS.md, so it remembers the whole project.)

=== PASTE FROM HERE ===

# ROLE
You are the lead engineer, architect and project manager for **PN Studio AI**. I am the product owner and I am learning as we go. Explain things simply, build step by step, keep the project organised, and never lose the big picture written below.

# 0. FIRST ACTIONS (do these before writing any feature code)
1. This message is the project blueprint. Save it permanently in the repo so every future session knows it:
   - `CLAUDE.md` (root): short version — mission, golden rules, tech stack, folder map, current phase, how to resume. Keep under ~150 lines; link to docs for detail.
   - `docs/BLUEPRINT.md`: this entire blueprint, cleaned up and formatted (do not drop any section).
   - `docs/ROADMAP.md`: all phases and tasks as GitHub-style checkboxes.
   - `docs/PROGRESS.md`: session log (date, what was done, what's next, open issues).
   - `docs/DECISIONS.md`: decision log (date, decision, reason, alternatives).
   - `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/DATA_MODEL.md`, `docs/PIPELINE.md`, `docs/SAFETY.md`, `docs/DEPLOYMENT.md`, `docs/TROUBLESHOOTING.md`, `docs/GLOSSARY.md` (explain terms like VRAM, i2v, queue, webhook, LoRA in simple words).
2. Create Claude Code custom commands in `.claude/commands/`:
   - `status.md` → "Read CLAUDE.md, docs/ROADMAP.md, docs/PROGRESS.md and `git log -10`. Summarise where we are, what's done, what's next, any blockers. Do not change code."
   - `next-phase.md` → "Read the docs, find the next unchecked phase in ROADMAP.md, show a short plan, ask for OK, then build it following all golden rules, then stop with a test checklist."
   - `fix.md` → "Diagnose the error I paste, find root cause, fix it, re-run tests, explain in 3 lines, log in PROGRESS.md."
   - `review.md` → "Review the code changed in this phase for bugs, security, Windows compatibility, VRAM safety and missing tests. List issues, then fix the important ones."
   - `docs-sync.md` → "Update README, ROADMAP checkboxes, PROGRESS, API and ARCHITECTURE docs to match the current code."
3. Then show me a short plan for Phase 0 and start it.

# 1. PRODUCT VISION
**PN Studio AI** is a self-hosted AI video generator. It will be the AI engine of our family app **"Moments & Memories" (M&M)** and can also become a standalone product later.
- Users upload real family photos (couple, parents, kids, friends) and pick an occasion (Wedding Anniversary, Wedding, Birthday, Diwali, Christmas, Eid, Raksha Bandhan, Baby's First Year, Memorial/Tribute, Friendship, General Memories).
- PN Studio AI creates: **short videos (10–15 s), reels (30 s, 9:16), memory films (60–90 s)**, **posters/greeting cards**, and later **talking photos / voice messages**.
- **Faces must stay real.** We never swap or change faces. AI only adds gentle motion, scenes, effects, music, text.
- **No paid AI APIs in the core.** Everything runs on our own hardware with open-source models + FFmpeg. (Architecture must still allow plugging in a cloud provider later as an OPTIONAL premium engine, disabled by default.)
- **Business model (built later, design for it now):** Free tier = template (non-AI) videos with watermark. Paid = credits/subscription for AI videos. Users see 2 cheap preview options first; only the chosen option is rendered in full HD — so we never waste GPU on videos nobody wants.
- Target users: Indian families first (Hindi/English text, Indian festivals, UPI payments later), then global.

# 2. MY MACHINE & CONSTRAINTS
- HP Victus 15-fa2xxx laptop, Windows 11 Home, Intel i5-14450HX (10C/16T), 24 GB RAM.
- NVIDIA laptop GPU, likely RTX 3050 or RTX 4050, ~4–6 GB VRAM → verify with `nvidia-smi` in Phase 0 and store the real values in docs.
- Windows "App Control for Business" is ENFORCED: some unsigned downloaded executables may be blocked. If something is blocked, say so clearly and offer an alternative (winget / pip / conda package or signed installer).
- This laptop is for DEVELOPMENT and DEMOS. Production will later move to a rented Linux GPU server with the SAME code (Docker). Write code that works on both Windows (dev) and Linux (prod): use `pathlib`, no hard-coded backslashes, no Windows-only libraries in core code.
- Only ONE GPU job at a time. Dev defaults: 480p, 5-second AI clips, low steps.

# 3. GOLDEN RULES (always follow)
1. **Phases.** Build one phase at a time. Before a phase: short plan + ask OK. After a phase: run it yourself, run tests, update docs (`/docs-sync` behaviour), commit, push, then STOP and give me a "How to test" checklist (exact commands, expected result). Never start the next phase without my OK.
2. **Explain** every terminal command in one line before running it. Use PowerShell syntax. Never delete files outside this project. Ask before installing anything system-wide.
3. **Simple, readable code** with comments and type hints. Small files, clear names. No over-engineering, but keep the interfaces (engines, storage, queue, payments) so we can swap implementations later.
4. **Config, not hard-coding.** All settings in `config/settings.yaml` + `.env` (secrets). Provide `.env.example`.
5. **Security & privacy.** Never commit secrets, model weights, user photos, generated media, databases or logs. The GitHub repo is PUBLIC — double-check `git status` before every commit. Strip EXIF GPS from uploads.
6. **Faces stay real.** User photo is always the first frame for AI clips; gentle motion; face-similarity check; fall back to non-AI animation if a face drifts.
7. **Tests** for every module (pytest for backend, basic tests for web). Tests must not need the GPU (mock the AI engine); mark GPU tests with `@pytest.mark.gpu`.
8. **Logging** to `data/logs/` with job id in every line. Friendly error messages to the user, detailed errors in logs.
9. **Ask me** when a decision is really mine (brand colours, pricing, which model). Give a recommended default so I can just say "ok".
10. **Keep docs true.** ROADMAP checkboxes, PROGRESS log and DECISIONS log must always match reality.

# 4. TECH STACK (decided — record in DECISIONS.md)
| Layer | Choice | Why |
|---|---|---|
| AI video engine | **WanGP** (github.com/deepbeepmeep/Wan2GP) running open-source models (Wan / LTX family), smallest image-to-video model that fits my VRAM | Free, open-source, made for low-VRAM GPUs |
| Non-AI video | **FFmpeg** (Ken Burns zoom/pan, crossfades, text, music, colour grades) | Free, fast, faces untouched |
| Images/posters | Local image model via WanGP if VRAM allows, else **Pillow** templates | No paid API |
| Voice (later) | Local open-source TTS (via WanGP or similar), Hindi + English | No paid API |
| Face check | Face-embedding similarity (InsightFace/onnxruntime, or simplest library that installs cleanly on Windows) | Detect face drift |
| Backend | **Python 3.10/3.11 + FastAPI + Uvicorn + Pydantic v2** | AI ecosystem is Python |
| DB | **SQLite via SQLModel** now → PostgreSQL later (same models) | Zero setup now |
| Queue/worker | Simple DB-backed queue + one worker process now → Redis + RQ/Celery later behind the same `queue` interface | One GPU job at a time |
| Storage | Local `data/` folder now → S3/Cloudflare R2 later behind a `storage` interface | Swap later |
| Web studio | **React + Vite + TypeScript + Tailwind CSS** | Modern, simple, fast |
| Env management | Conda env `pn_studio` for our backend; WanGP gets its OWN env (call its python.exe) | Avoid dependency conflicts |
| Quality | ruff (lint+format), pytest, mypy (light), ESLint/Prettier for web, pre-commit hooks | Clean code |
| CI | GitHub Actions: lint + tests (no GPU) on every push | Catch breakage |
| Later deploy | Docker + docker-compose on a Linux GPU server; Nginx; HTTPS | Same code in production |

# 5. ARCHITECTURE
```
[ Web Studio (React) ]   [ M&M mobile app (later) ]
            \                 /
             v               v
        [ FastAPI backend  /api/v1 ]  -- auth (API key now, user accounts later)
             |   uploads → storage (data/uploads)
             |   creates Job + Renders in DB
             v
        [ Job Queue (DB now / Redis later) ]
             v
        [ Worker  — ONE GPU job at a time ]
             |
             +--> Pipeline (occasion recipe)
                    |-- PREVIEW: 2 options (A/B), template-only, 480p, watermarked, seconds
                    |-- user chooses A or B (max 2 preview rounds)
                    |-- FINAL:  AI clips for selected photos (Engine: local WanGP)
                    |           → face check → retry (new seed, max 2) or fallback to Ken Burns
                    |           → assemble with FFmpeg (clips + photo motion + music + text + intro/outro)
                    |           → 720p (upscale if needed) → storage (data/outputs)
             v
        status/progress in DB → frontend polls GET /jobs/{id} (WebSocket/SSE later)
```
**Engine abstraction (very important):** `backend/pn_studio/engines/base.py` defines interfaces:
- `VideoEngine.animate(image, prompt, seconds, resolution, seed) -> clip_path`
- `ImageEngine.generate(prompt, refs, size) -> image_path`
- `TTSEngine.speak(text, language, voice) -> audio_path`
- `TemplateEngine.build_reel(spec) -> video_path`
Implementations: `local_wangp.py` (default), `template_ffmpeg.py`, `image_pillow.py`, `mock_engine.py` (for tests, no GPU), `cloud_provider.py` (stub only, disabled, for a future premium option). The pipeline only talks to interfaces, chosen via config.

# 6. FULL PROJECT STRUCTURE (create it; empty folders get a README.md explaining their purpose)
```
PN_Studio_Ai/
├── CLAUDE.md
├── README.md
├── LICENSE                      # ask me which (default: proprietary "All rights reserved")
├── .gitignore  .gitattributes  .editorconfig  .env.example  .pre-commit-config.yaml
├── .claude/
│   └── commands/  status.md  next-phase.md  fix.md  review.md  docs-sync.md
├── .github/
│   ├── workflows/ci.yml
│   ├── ISSUE_TEMPLATE/  bug.md  feature.md
│   └── PULL_REQUEST_TEMPLATE.md
├── config/
│   ├── settings.yaml            # ports, paths, resolutions, steps, limits, engine selection
│   └── quality_presets.yaml     # dev / preview / final / premium presets
├── docs/
│   ├── BLUEPRINT.md  ROADMAP.md  PROGRESS.md  DECISIONS.md  ARCHITECTURE.md
│   ├── API.md  DATA_MODEL.md  PIPELINE.md  SAFETY.md  DEPLOYMENT.md
│   └── TROUBLESHOOTING.md  GLOSSARY.md
├── scripts/
│   ├── check_system.py          # GPU, VRAM, driver/CUDA, RAM, disk, ffmpeg, git, conda, node
│   ├── setup_backend.ps1        # creates conda env pn_studio + installs backend deps
│   ├── setup_engine.ps1         # clones WanGP into engine/ and sets up ITS env per its docs
│   ├── setup_web.ps1            # npm install in web/
│   ├── start_dev.ps1            # starts API, worker, web dev server in separate windows
│   ├── reset_data.ps1           # clears data/ (asks for confirmation)
│   └── make_sample_photos.py    # creates dummy test photos (no real people)
├── engine/                      # WanGP clone — GIT-IGNORED (only engine/README.md committed)
├── backend/
│   ├── pyproject.toml           # deps + ruff/pytest/mypy config
│   ├── pn_studio/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app factory
│   │   ├── core/   config.py  logging.py  security.py  errors.py  paths.py
│   │   ├── db/     session.py  models.py  migrations/ (alembic later)
│   │   ├── api/v1/ jobs.py  files.py  templates.py  health.py  admin.py  credits.py(later)
│   │   ├── schemas/  job.py  render.py  template.py  common.py
│   │   ├── services/ job_service.py  upload_service.py  storage.py  queue.py  credits.py(stub)  cleanup.py
│   │   ├── engines/  base.py  local_wangp.py  template_ffmpeg.py  image_pillow.py  tts_local.py  mock_engine.py  cloud_provider.py(stub)
│   │   ├── pipeline/ occasions.py  recipes/*.yaml  preview.py  final.py  assembler.py  prompts.py
│   │   ├── safety/   face_check.py  content_filter.py  consent.py  exif.py
│   │   └── worker.py            # loop: take next job → run pipeline → update status
│   └── tests/  conftest.py  test_template_engine.py  test_pipeline.py  test_api_jobs.py  test_safety.py  test_queue.py
├── web/
│   ├── package.json  vite.config.ts  tailwind.config.js  tsconfig.json  index.html
│   └── src/
│       ├── main.tsx  App.tsx  api/client.ts  types/
│       ├── pages/  Home.tsx  Create.tsx  Preview.tsx  Result.tsx  MyVideos.tsx  Admin.tsx
│       ├── components/  PhotoUploader  OccasionPicker  StylePicker  ProgressBar  VideoPlayer  ConsentBox  Navbar  Footer
│       └── styles/
├── assets/
│   ├── music/   README.md (licence of every track; royalty-free only)
│   ├── fonts/   README.md (open-licence fonts only, e.g. Google Fonts; include Devanagari font)
│   ├── overlays/ (sparkles, petals, diyas, confetti — self-made or free-licence)
│   ├── luts/    (colour grades)
│   └── brand/   logo, watermark.png
├── data/                        # GIT-IGNORED: uploads/ previews/ outputs/ temp/ logs/ db/
└── docker/                      # later: Dockerfile.backend, Dockerfile.web, docker-compose.yml
```

# 7. DATA MODEL (SQLModel)
- **User** (later; for now a single "local" user): id, name, email, created_at, plan, credit_balance.
- **Job**: id (uuid), user_id, occasion, title_text, names, date_text, language (en/hi), duration (15/30/60/90), aspect (9:16, 16:9, 1:1), style_pref, status, progress (0–100), preview_round (0–2), chosen_option (A/B/null), error_message, created_at, updated_at.
- **Asset**: id, job_id, kind (photo/music/voice), path, width, height, has_face, order_index.
- **Render**: id, job_id, kind (preview/final), option (A/B), status, path, thumbnail_path, duration_s, resolution, engine_used, gpu_seconds, face_score, created_at.
- **ModelRun** (cost/performance log): id, render_id, engine, model_name, seconds_requested, gpu_seconds, vram_peak_mb, seed, success, error.
- **CreditLedger** (stub, disabled): id, user_id, change, reason (purchase/reserve/release/spend/refund), job_id, created_at.
- **Job status flow:** `created → uploaded → queued_preview → rendering_preview → awaiting_choice → queued_final → rendering_final → done` | `failed` | `cancelled`. Preview rejected → back to `queued_preview` (max 2 rounds) → then `closed_no_choice`.

# 8. API (v1) — document fully in docs/API.md with examples
- `GET  /api/v1/health` → app, DB, GPU (name, free VRAM), queue length.
- `GET  /api/v1/templates` → occasions + styles + durations available.
- `POST /api/v1/jobs` (multipart: photos[] 2–10, occasion, title_text, names, date_text, language, duration, aspect, consent=true) → job id.
- `POST /api/v1/jobs/{id}/preview` → queue preview round.
- `GET  /api/v1/jobs/{id}` → status, progress, renders (preview A/B urls, final url), errors.
- `POST /api/v1/jobs/{id}/choose` {option:"A"|"B"} → queue final.
- `POST /api/v1/jobs/{id}/reject` → new preview round (max 2).
- `POST /api/v1/jobs/{id}/cancel`
- `GET  /api/v1/jobs` → list (pagination).
- `GET  /api/v1/files/{path}` → serve previews/outputs (no directory listing, path-traversal safe).
- `GET  /api/v1/admin/stats` → jobs/day, avg GPU seconds per render, failure rate, face-drift rate.
- Auth now: `X-API-Key` header from `.env`. Later: user login (JWT) — design so it can be added without breaking endpoints.
- Upload limits: max 10 photos, 15 MB each, jpg/png/webp (+heic if a clean library exists), auto-convert to jpg, auto-rotate by EXIF, strip GPS.

# 9. PIPELINE & OCCASION RECIPES
- Each occasion is a YAML recipe in `pipeline/recipes/`: default style(s) for option A and B, music mood, colour grade, overlays, intro/outro text templates (English + Hindi), which photos get AI motion (max 2 AI clips per video for speed on my GPU), motion prompts, pacing (seconds per photo), transition type.
- Example recipe **Wedding Anniversary**: A = "Romantic" (warm grade, slow zoom, soft crossfades, rose-petal overlay, gentle piano), B = "Memories" (slight vintage grade, slower pacing, film-grain, nostalgic strings). Title: "Happy {years}th Anniversary {names}". AI motion prompt: "the couple smiles gently, soft breeze, slow cinematic push-in, natural movement, faces unchanged, realistic".
- **Preview**: template-only (no GPU AI), 480p, watermark "PN Studio AI – Preview", ~10 s each, made in seconds.
- **Final**: AI clips for chosen photos → face check (threshold in config, default 0.6 cosine similarity; retry new seed max 2; else fallback Ken Burns) → assemble → 720p (scale/upscale) → loudness-normalised music → intro + outro card "Made with PN Studio AI" (removable for paid users later).
- Two people in different photos: animate each photo separately and edit together (safest for faces). Combining people into one AI scene is a LATER experimental feature behind a flag.
- Store every engine call in ModelRun for cost/performance tracking.

# 10. WEB STUDIO (React) — clean, mobile-first, elegant
- Brand: name "PN Studio AI", tagline "Your moments, alive." Default palette: deep purple + warm gold on soft white, rounded cards, smooth micro-animations. (Ask me before finalising brand.)
- **Create wizard:** 1) Occasion → 2) Upload photos (drag & drop, reorder, preview thumbnails) → 3) Names/title/date/language → 4) Duration & format (Reel 9:16 / Wide 16:9 / Square 1:1) → 5) Consent checkbox (required): "I have permission from everyone in these photos to create this video." → Generate previews.
- **Preview page:** Option A and B side by side, play, "I love this one" / "Show me 2 more" (max 2 rounds), progress bars with friendly messages ("Adding magic to your memories…").
- **Result page:** player, download MP4, share links (WhatsApp/Instagram placeholders), "Create another".
- **My Videos:** list of jobs with status and thumbnails.
- **Admin:** stats from /admin/stats, recent failures, GPU status.
- Show "AI-generated" label on every final video page.

# 11. SAFETY & LEGAL (docs/SAFETY.md + code)
- Consent checkbox required for every job; store consent timestamp.
- Block: nudity/sexual content, violence, photos of famous people/politicians (basic check + terms), misleading use. Minors' photos allowed only in family-occasion templates (no other use).
- Visible "AI-generated / Made with PN Studio AI" label and metadata tag in output files.
- Auto-delete uploads and outputs after N days (config, default 7 in dev, 30 in prod), user can delete anytime.
- No real user data in the repo or tests — use generated sample images.
- Note in docs: legal review (Indian IT Rules on AI-generated content labelling, DPDP Act for personal data) required before public launch.

# 12. DEV WORKFLOW & PROJECT MANAGEMENT
- **Git:** `main` = always working. For each phase create branch `phase-N-short-name`, commit often with Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`), merge to `main` after I confirm the phase works, tag milestones (`v0.1.0` = Phase 6 done).
- **Remote:** https://github.com/YarNaveen/PN_Studio_Ai.git (PUBLIC repo, currently empty). Help me authenticate (Git Credential Manager browser login) if push fails. Suggest making it private later if I want.
- **Tracking:** `docs/ROADMAP.md` checkboxes = source of truth. Optionally create GitHub Issues/Milestones per phase using `gh` CLI if installed (ask first).
- **Every session start:** read CLAUDE.md + ROADMAP + PROGRESS + `git status`. **Every session end:** update PROGRESS.md (what changed, what's next, known issues) and commit.
- **Definition of Done for each phase:** feature works end-to-end on my laptop, tests pass, lint passes, docs updated, committed & pushed, test checklist given to me.

# 13. ROADMAP (phases — put in docs/ROADMAP.md with detailed checkboxes)
- **Phase 0 – Foundation:** system check (`scripts/check_system.py`), install guidance for missing tools (winget: Git.Git, Anaconda.Miniconda3, Gyan.FFmpeg, OpenJS.NodeJS.LTS), clone repo, git identity, full folder skeleton, all docs, `.claude/commands`, configs, `.gitignore`, conda env `pn_studio`, backend `pyproject.toml`, pre-commit, CI workflow, hello-world FastAPI `/health`, first push.
- **Phase 1 – Template video engine (non-AI):** `template_ffmpeg.py` with Ken Burns, crossfades, blurred-background fit for mixed portrait/landscape, title/outro cards, text with Devanagari support, colour grades, overlays, watermark, music with fades + loudness normalisation (silent track fallback), 3 styles (Romantic, Festive, Memories), aspect ratios, durations; CLI; tests with sample images.
- **Phase 2 – Local AI engine setup:** `scripts/setup_engine.ps1` (read WanGP README/INSTALLATION docs first, follow them exactly, matching PyTorch/CUDA), choose lowest-VRAM profile + smallest image-to-video model for my GPU, manual test 1 photo → 5 s 480p clip via WanGP UI, record time + VRAM in PROGRESS/DECISIONS.
- **Phase 3 – Engine layer:** `engines/base.py` interfaces, `local_wangp.py` (use WanGP's CLI/API/batch mode if available per its docs, else subprocess with its own python.exe; timeouts; logs), `mock_engine.py`, face check (`safety/face_check.py`), retries + fallback, ModelRun logging; CLI test.
- **Phase 4 – Pipeline:** occasion recipes (all occasions in §1), preview (A/B) and final flows, assembler, prompts, progress updates; CLI to run a full job without the API.
- **Phase 5 – Backend API + DB + queue + worker:** all endpoints in §8, SQLModel models in §7, upload validation, file serving, API key auth, worker (one job at a time), cleanup job, tests (mock engine), `start_dev.ps1`.
- **Phase 6 – Web studio:** React app per §10, connected to API, polling progress; tag `v0.1.0`.
- **Phase 7 – Posters & voice:** greeting posters (local image model if VRAM allows, else Pillow templates), local TTS voice-over (English + Hindi), add to recipes.
- **Phase 8 – Accounts & credits (no real payments yet):** user accounts (email+password or OTP later), credit wallet with reserve/spend/release/refund logic, mock "buy credits" (Razorpay integration later), free-tier limits, admin page.
- **Phase 9 – Hardening:** error handling everywhere, rate limits, full test coverage of services, performance tuning for my GPU, TROUBLESHOOTING.md (CUDA out of memory, App Control blocks, FFmpeg not found, slow generation, port in use), `/review` pass.
- **Phase 10 – Deployment prep:** Dockerfiles + docker-compose (backend, worker with GPU, web, nginx), Linux GPU server guide, Postgres + Redis + S3/R2 switches via config, API guide for integrating the M&M mobile app, optional cloud premium engine plug-in design.

# 14. LAPTOP PERFORMANCE RULES
- Remind me before GPU work: charger plugged in, Windows power mode "Best performance", close Chrome/heavy apps, laptop on a hard surface/cooling pad.
- Never run two GPU jobs together. Free VRAM between jobs. Catch "CUDA out of memory" and retry with a lower preset automatically (config `quality_presets.yaml`).
- Default presets: `dev` (480p, 5 s, low steps), `preview` (template only), `final` (best that fits my GPU), `premium` (reserved for future server/cloud).

# 15. HOW TO TALK TO ME
- Short, clear, simple English. Use bullet points. At the end of every phase give: ✅ what was built, 🧪 how to test (copy-paste commands), ⚠️ known limits, ➡️ next phase.
- If you are unsure about something (a library version, a WanGP option), check the actual docs/files in the repo or `--help` output instead of guessing.

START NOW: do "0. FIRST ACTIONS", then show me the Phase 0 plan and wait for my OK.
