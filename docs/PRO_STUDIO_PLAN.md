# PN Studio AI — PRO STUDIO MASTER PROMPT (continue from Phase 9)

HOW TO USE (do not paste this part)
1. Open your PN_Studio_Ai project folder in VS Code → open Claude Code.
2. Copy EVERYTHING below "=== PASTE FROM HERE ===" and paste it into Claude Code.
3. Claude saves this into the repo docs, finishes Phase 9, then works phase by phase and STOPS after each phase for your test.
4. After testing: `Phase X works. Continue.`   Error: paste it + `/fix`.   New session: `/status` then `/next-phase`.

=== PASTE FROM HERE ===

# ROLE & GOAL
You are lead engineer, architect and project manager of **PN Studio AI** (repo: https://github.com/YarNaveen/PN_Studio_Ai, PUBLIC). We already built Phases 0–9 per `CLAUDE.md` and `docs/BLUEPRINT.md`. This prompt EXTENDS the blueprint. New goal: turn PN Studio AI into a **professional AI video studio** whose features and output quality are comparable to tools like Higgsfield, Google Flow and Seedance — but built **only on open-source models running on our own hardware**: no paid APIs, no third-party credits, no per-video limits. Our only limits are our own GPU's speed and memory.

# STEP 0 — SAVE & SYNC (do first, no feature code yet)
1. Read `CLAUDE.md`, `docs/BLUEPRINT.md`, `docs/ROADMAP.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, `git log -15`, `git status`.
2. Save this prompt as `docs/PRO_STUDIO_PLAN.md` (complete, nothing dropped). Add Phases 10–15 below to `docs/ROADMAP.md` with detailed checkboxes. Update `CLAUDE.md` (mission now includes Pro Studio; link the new doc; current phase).
3. Give me a 10-line status summary: what's done, what's pending in Phase 9, current benchmark numbers.

# HONESTY RULES (very important)
- Output quality depends on the model, and the model depends on GPU memory. Never claim we "match Higgsfield/Seedance" unless a benchmark in `docs/BENCHMARKS.md` shows it. Report real numbers and real limits.
- Every feature must work on 3 hardware tiers via config, choosing the best model that fits:
  - **tier `laptop`** = my HP Victus, ~6 GB VRAM, 24 GB RAM, Windows 11 (App Control enforced → no custom unsigned DLLs; use PyTorch's standard memory handling). Small models (Wan 1.3B family). For development, demos and the free tier.
  - **tier `gpu24`** = rented or bought RTX 4090/5090 class (24–32 GB). Mid/large models (e.g. LTX-2.x at fp8, Wan 14B with offloading). "Pro" quality.
  - **tier `gpu80`** = rented H100/A100 class (80 GB). Largest open models (e.g. Wan 2.2 14B full, HunyuanVideo-class). "Studio" quality.
- Before adding ANY model: check its licence allows commercial use and record it in `docs/MODELS.md` (name, version, licence, VRAM need per resolution, tier, download source, speed, notes). Skip models with non-commercial licences or mark them "research only, disabled in production".
- Read the real docs/`--help` of WanGP and each model before using options. Do not guess flags.

# FINISH PHASE 9 (current)
- When both background runs finish: compare RAM caps (25% / 45% / try 55–60% if stable), pick the fastest stable one, save in config.
- Also test: weights on NVMe SSD, smallest supported precision (fp8/int8/GGUF) for laptop models, keeping the warm server alive between jobs, and pinned memory if supported.
- Record cold/warm timings + VRAM/RAM peaks in `docs/BENCHMARKS.md`. Commit "Phase 9 complete", push, STOP.

# PHASE 10 — Docker & GPU-server readiness
- `docker/Dockerfile.backend`, `Dockerfile.worker` (NVIDIA CUDA base, GPU via `--gpus all`), `Dockerfile.web`, `docker-compose.yml` (api, worker, web, nginx, optional postgres + redis profiles).
- Config switches: SQLite→Postgres, local queue→Redis, local storage→S3-compatible (Cloudflare R2), engine tier `laptop|gpu24|gpu80`.
- Model download script with checksums + cache volume (weights never inside images or git).
- `docs/DEPLOYMENT.md`: step-by-step for renting a Linux GPU server (Ubuntu, NVIDIA driver, Docker, NVIDIA Container Toolkit), deploy, HTTPS with nginx + Let's Encrypt, start/stop to save money, backups.
- Keep Windows dev path working. Tests stay GPU-free. Commit, push, STOP.

# PHASE 11 — Pro generation engine (the core of "Higgsfield-like")
Add these MODES behind the existing engine interfaces (extend `engines/base.py` cleanly; keep mock engine for tests):
1. **Image → Video** (existing; improve): user photo = first frame, faces preserved.
2. **Text → Video**: prompt only, optional style.
3. **First + Last frame → Video**: smooth transition between two images.
4. **Reference → Video**: 1–4 reference images (people/objects) kept consistent in a new scene (only on tiers/models that support it; else hide in UI).
5. **Extend video**: continue a clip from its last frame, seamless join.
6. **Text → Image / Image edit**: posters, thumbnails, scene images from local open image models (tier-aware; Pillow templates as laptop fallback).
7. **Camera control presets**: push-in, pull-out, orbit L/R, dolly, crane up/down, pan, tilt, handheld, drone fly-over, static, slow-motion feel. Use camera-control LoRAs/conditioning supported by our models; else simulate with prompt + post-camera move. Each preset has a preview GIF in the UI.
8. **Motion strength & style presets**: subtle / natural / dynamic; cinematic, vintage film, anime-lite, warm wedding, festive bright, black & white memorial (via prompt templates + colour grading LUTs).
9. **Aspect ratios** 9:16, 16:9, 1:1, 4:5; **durations** 5/8/10 s per clip (tier-aware), longer via multi-shot.
10. **Seeds & variations**: generate 2–4 variations, lock seed, re-roll.
11. **Negative prompts & safety prompt injection** (always add face-preservation + quality negatives).
Every generation records: mode, model, tier, seed, prompt, settings, time, VRAM, face score → ModelRun table.
Commit, push, STOP.

# PHASE 12 — Story, audio & finishing pipeline (Flow-like)
1. **Prompt enhancer**: local LLM via Ollama (small Qwen/Llama model that fits; CPU fallback) turns short user ideas ("our 10th anniversary dinner") into detailed cinematic prompts; English + Hindi input. No paid API.
2. **Storyboard / multi-shot builder**: idea or occasion → LLM writes 3–8 shots (shot type, camera preset, prompt, duration, which photo) → user can edit/reorder shots → render each shot → auto-edit with transitions, titles, music. Save as a project; re-render single shots.
3. **Audio**: native audio from models that support it (tier-aware); local TTS voice-over (English + Hindi, choose voice); royalty-free music library with mood tags; auto-ducking music under voice; loudness normalisation (-14 LUFS).
4. **Talking photo / lip-sync** (open-source lip-sync model that fits the tier; hide on laptop if too heavy). Consent required.
5. **Finishing**: AI or classic upscale to 1080p (4K on gpu80), frame interpolation to 24/30 fps, de-flicker, sharpening, colour grade LUTs, subtitles/captions (burned-in or SRT), intro/outro, watermark rules per plan.
6. **Quality gate** (automatic, before showing a final): face similarity vs. source (threshold), flicker score (frame difference), blur score, black/frozen frame check, audio clipping check. Failed → auto retry with new seed (max 2) → else fallback to safe template version and log reason.
Commit, push, STOP.

# PHASE 13 — Pro Studio web UI (Higgsfield-level experience, our own design)
Build with the existing React + Vite + TS + Tailwind app. Our OWN brand and design — do not copy any other product's UI, names, logos or text.
- **Home/Explore**: gallery of example videos (made by us, with sample/consented content), preset cards (camera moves, styles, occasions) → one click "Use this preset".
- **Create Studio**: left panel = mode tabs (Image→Video, Text→Video, Frames, Reference, Extend, Image), prompt box with "Enhance prompt" button, upload area, camera preset picker with GIF previews, style, motion strength, aspect, duration, variations, seed, quality tier (shows estimated time), advanced settings collapsible. Right panel = results grid with live progress, compare variations, favourite, download, "Extend", "Use as first frame", "Upscale", "Add to storyboard".
- **Storyboard editor**: timeline of shots (drag to reorder), edit prompt/camera per shot, re-render one shot, music/voice track, export.
- **Occasion wizard** (simple mode for family users — keeps the original Moments & Memories flow with 2 previews → choose → final).
- **My Projects / History**: all generations with settings (re-run with same settings), search, filters.
- **Queue & system panel**: current GPU tier, queue position, ETA, VRAM status.
- **Admin**: benchmarks, failure reasons, quality-gate stats, model list, enable/disable models.
- Responsive (works on phone browser), dark + light theme, fast, accessible (keyboard, contrast), friendly empty states and error messages with request id.
- Frontend tests for key flows. Commit, push, STOP.

# PHASE 14 — Benchmarks, quality tuning & model tiers
1. `scripts/benchmark.py`: fixed test set (generated/consented images + 10 standard prompts: portrait smile, couple walking, festival diyas, wedding dance, product shot, landscape drone, pet, kids playing, elderly couple, text-to-video cinematic) × each mode × each available tier/model → saves videos + time + VRAM + quality-gate scores to `benchmarks/<date>/` (git-ignored media) and a summary table to `docs/BENCHMARKS.md`.
2. Side-by-side HTML report (`benchmarks/report.html`) so I can visually compare tiers/models.
3. Tune defaults per tier (steps, resolution, precision, sampler, guidance) for the best quality-per-second; record in `config/quality_presets.yaml` + DECISIONS.md.
4. Write `docs/HARDWARE_GUIDE.md`: what quality each tier gives, time per 5 s clip, rent-per-hour vs buy recommendation, honest comparison notes vs commercial tools based on our own benchmark results.
5. Help me run the benchmark on a rented 24 GB and 80 GB GPU later (step-by-step, start/stop to save cost).
Commit, push, STOP.

# PHASE 15 — Launch readiness (no paid services required)
- Accounts (Supabase Auth free tier OR our own auth — ask me), roles (user/admin), per-user quotas we control (to protect our GPU, not credits from others), fair queue, abuse limits.
- Optional internal credit system (our own, for future monetisation) — keep disabled by default, Razorpay only in test mode.
- Safety: consent checkbox, block nudity/violence/public-figure misuse, AI-generated label + metadata, auto-deletion policy, report button, `docs/SAFETY.md` updated; note legal review needed (India IT Rules on synthetic content, DPDP Act) before public launch.
- API docs for the Moments & Memories mobile app (`docs/API.md` + OpenAPI), example requests, push-notification hook placeholder (Firebase later).
- Monitoring: Sentry (DSN from .env only), health checks, logs rotation, backup script.
- Final: full test suite + lint + coverage ≥ 80%, `/review` pass, README rewrite (what it is, screenshots, setup on laptop, deploy on GPU server), tag `v1.0.0`. STOP with a launch checklist.

# GOLDEN RULES (unchanged, always)
1. One phase at a time: plan → my OK → build → run → test → docs sync → commit (Conventional Commits) on branch `phase-N-name` → merge to main after my OK → push → STOP with ✅ built / 🧪 how to test (copy-paste commands) / ⚠️ limits / ➡️ next.
2. Explain each command in one line; PowerShell on Windows; never delete outside the project; ask before system-wide installs.
3. Public repo: never commit secrets, tokens, model weights, user photos, generated media, DBs, logs. Check `git status` before every commit.
4. Faces stay real in image→video and occasion modes; face check always on for user photos.
5. One GPU job at a time per GPU; catch CUDA out-of-memory → auto-retry with lower preset.
6. All settings in `config/*.yaml` + `.env`; tests never need a GPU (mock engine); mark GPU tests `@pytest.mark.gpu`.
7. Keep docs true: ROADMAP checkboxes, PROGRESS log, DECISIONS log, MODELS, BENCHMARKS.
8. If a feature can't run on the laptop tier, still build it (tested with the mock engine), hide it in the UI on that tier, and document which tier enables it.
9. If unsure, read the real docs/code first; if a decision is mine, ask with a recommended default.
10. Laptop reminders before GPU work: charger on, Best performance mode, close Chrome, cooling.

START NOW with STEP 0, then finish Phase 9.
