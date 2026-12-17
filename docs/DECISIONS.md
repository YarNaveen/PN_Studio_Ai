# Decision Log

Format: **date — decision** · reason · alternatives considered.

| # | Date | Decision | Reason | Alternatives |
|---|------|----------|--------|--------------|
| 1 | 2026-12-16 | AI video engine: **WanGP** (Wan / LTX i2v models), smallest i2v model that fits 6 GB | Free, open-source, built for low-VRAM GPUs | ComfyUI, raw diffusers, paid APIs (rejected: cost/privacy) |
| 2 | 2026-12-16 | Non-AI video: **FFmpeg** | Free, fast, never touches faces | MoviePy (slower, wraps FFmpeg anyway) |
| 3 | 2026-12-16 | Posters: local image model via WanGP if VRAM allows, else **Pillow** templates | No paid API | Paid image APIs |
| 4 | 2026-12-16 | Voice (later): local open-source TTS, Hindi + English | No paid API | Cloud TTS |
| 5 | 2026-12-16 | Face check: face-embedding cosine similarity (InsightFace/onnxruntime or simplest lib that installs on Windows), threshold 0.6 | Detect face drift in AI clips | Manual review only |
| 6 | 2026-12-16 | Backend: **Python 3.11 + FastAPI + Uvicorn + Pydantic v2** | AI ecosystem is Python | Node/Express |
| 7 | 2026-12-16 | DB: ~~SQLite now → Postgres later~~ → see #16 | — | — |
| 8 | 2026-12-16 | Queue: DB-backed queue + 1 worker → Redis + RQ/Celery later, same interface | One GPU job at a time; no extra services in dev | Redis now |
| 9 | 2026-12-16 | Storage: local `data/` → S3/R2 later behind `storage` interface | Swap later without code changes | S3 now |
| 10 | 2026-12-16 | Web: **React + Vite + TypeScript + Tailwind** | Modern, simple, fast | Next.js (more than needed) |
| 11 | 2026-12-16 | Envs: separate env for backend; WanGP gets its OWN env | Avoid PyTorch/CUDA dependency conflicts | One shared env |
| 12 | 2026-12-16 | Quality: ruff, pytest, mypy (light), ESLint/Prettier, pre-commit; CI on GitHub Actions (no GPU) | Clean code, catch breakage | — |
| 13 | 2026-12-16 | Deploy later: Docker + compose on Linux GPU server, Nginx, HTTPS | Same code in production | Serverless GPU |
| 14 | 2026-12-16 | Python version for `pn_studio` env: **3.11** | Best wheel coverage for FastAPI + onnxruntime/insightface; matches blueprint 3.10/3.11 | 3.12 (already on system, but some AI libs lag) |
| 15 | 2026-12-16 | Backend env = **Python 3.11 venv** (`.venv`), not conda | Miniforge installer failed (exit 2) on this laptop; official signed Python installer works; venv is built-in, free, same on Linux/Docker | Miniforge/Miniconda (failed; Anaconda defaults channel also has commercial ToS), uv |
| 16 | 2026-12-16 | DB = **Supabase Postgres (free tier)** via `DATABASE_URL`, project (see #22); SQLite fallback when empty (offline dev + tests) | Owner's choice; free managed Postgres; Supabase Auth can power user accounts in Phase 8 | Local SQLite only, self-hosted Postgres |
| 17 | 2026-12-16 | Connect to Supabase through the **Session pooler** URL (port 5432), driver psycopg 3 | Direct connection is IPv6-only on the free plan; pooler works over IPv4 | Direct connection, Transaction pooler (6543, no prepared statements) |
| 18 | 2026-12-16 | Media (photos/videos) stay in **local `data/`**, not Supabase Storage | Supabase free Storage is only 1 GB — videos would fill it fast; R2 free tier (10 GB) is an option later | Supabase Storage |
| 19 | 2026-12-16 | **Free-of-cost rule:** every tool/service must be free (open source or a free tier). Paid options only as optional, disabled plug-ins | Owner requirement | — |
| 20 | 2026-12-16 | SQLAlchemy installed **without compiled extensions** on Windows | Windows App Control blocks its unsigned `.pyd` files; pure-Python mode has the same features | Asking IT to allow-list the files |
| 21 | 2026-12-16 | pip uses the **Windows certificate store** (`truststore`) | This network inspects HTTPS; default pip certs fail. Keeps full TLS verification | Disabling SSL verification (unsafe) |
| 22 | 2026-12-17 | Switch Supabase to a **new free account/project** `cqkijgbfvoomnwhebhdq` (West EU) | Owner wants a fresh free-tier quota for this project | Keep old project `hhospswzobkmlacvcvlz` |
| 23 | 2026-12-17 | Owner: build all phases **without waiting for OK**; only stop for sign-ins | Faster progress | Phase-by-phase approval |
| 24 | 2026-12-17 | Titles drawn with **FFmpeg drawtext (HarfBuzz)**, not Pillow | Pillow here has no libraqm → Devanagari would render broken; drawtext shapes it correctly | Pillow + raqm (not available on Windows wheels) |
| 25 | 2026-12-17 | Fonts: `assets/fonts/` first, else system fonts (Nirmala UI / Georgia on Windows, Noto in Linux/CI) | Free, nothing to download or license | Bundling Google Fonts now |
| 26 | 2026-12-17 | Music: tracks from `assets/music/<mood>/` if present, else **original synthesised pads** (FFmpeg aevalsrc) | Free and licence-safe; real royalty-free tracks can be added any time | Downloading stock music |
| 27 | 2026-12-17 | Overlays generated with Pillow (petals, sparkles, confetti, dust, bokeh, diyas), cached as PNG .mov | No asset licences needed | Downloaded overlay packs |
| 28 | 2026-12-17 | Whole reel rendered in **one FFmpeg command** (filtergraph script via `-/filter_complex`) | Fast (15 s reel ≈ 13 s at 480p), no intermediate re-encodes | Per-clip renders + concat |
| 29 | 2026-12-17 | Face check = **OpenCV YuNet (detect) + SFace (embed)**, cosine threshold **0.45**; models auto-downloaded to `data/models/` (~39 MB) | Installs on Windows with no compiler; OpenCV's same-person cut-off is 0.363, 0.45 is stricter. Replaces #5 (InsightFace 0.6 scale doesn't apply to SFace) | InsightFace (needs build tools on Windows) |
| 30 | 2026-12-17 | WanGP model **`ti2v_2_2_fastwan`** (Wan2.2 TI2V 5B + FastWan, 3 steps), profile 4, `--attention sdpa`, own venv (torch 2.10 cu130) | Smallest/fastest i2v that fits 6 GB; weights free from Hugging Face (no login) | LTX Video (lower quality), Wan 2.1 14B (too big) |
| 31 | 2026-12-17 | WanGP called via its **Python API** in a subprocess (`engines/wangp_runner.py` run by WanGP's own python) | Keeps torch out of the backend env; timeouts + OOM detection | Driving the Gradio UI |
| 32 | 2026-12-17 | No face checker available → **no AI clips** (Ken Burns only) while `face_check_required: true` | Golden rule: faces stay real | Use AI clips unchecked |
| 33 | 2026-12-17 | Previews = template only (no GPU), 480p, 10 s, watermarked; final = 720p with up to 2 AI clips | Cheap A/B choice before spending GPU time | AI previews (too slow on 6 GB) |
| 34 | 2026-12-17 | DB tables named `pn_*`, created at start with `create_all` (no Alembic yet); **RLS enabled, no policies** on Supabase | Shared DB with M&M later; Supabase exposes `public` tables via REST — RLS blocks that, backend (owner) bypasses it | Alembic now (add when a column changes), separate schema |
| 35 | 2026-12-17 | Files served by **signed, expiring links** (HMAC, 6 h), only `previews/` + `outputs/`, never uploads | `<video>` can't send headers; no listing; path-traversal safe | API key in the URL (leaks in logs) |
| 36 | 2026-12-17 | API key: dev without a key = open (127.0.0.1 only); prod without a key = refuse | Easy local dev, safe default in production | Always require a key |
| 37 | 2026-12-17 | Queue = job status in the DB, claimed with a conditional UPDATE; 1 worker process; stuck jobs re-queued at start | One GPU job at a time, no extra services; Redis later behind the same functions | Redis/RQ now |
| 38 | 2026-12-17 | Uploads re-encoded to JPEG with **no metadata** (GPS + camera data removed), upright, max 4096 px | Privacy golden rule; real format checked by decoding | Keep originals |
| 39 | 2026-12-17 | WanGP runner uses `truststore` (Windows cert store) for Hugging Face downloads | This network inspects HTTPS; verification stays on | Disabling SSL checks (unsafe) |
| 40 | 2026-12-17 | Web: React 19 + Vite 8 + Tailwind 4; dev proxy `/api` → FastAPI (no CORS); npm uses `NODE_USE_SYSTEM_CA=1` | Native build tools (rolldown, tailwind oxide) run fine under App Control; system certs for HTTPS inspection | Next.js |
| 41 | 2026-12-17 | Brand: peacock + marigold, rani only for the AI label; one typeface **Mukta** (Latin + Devanagari, free OFL) | Indian, festive but calm; English and Hindi look like one voice. Owner can change | Separate Hindi font |
| 42 | 2026-12-17 | WanGP runner puts a placeholder `soxr` module in place when App Control blocks its DLL | Only librosa's audio resampler needs it; i2v never resamples; security policy untouched | Asking IT to allow-list the DLL |
| 43 | 2026-12-17 | AI animates **only photos with a detectable face**; added frame rules to every prompt | First GPU test invented a hand and changed a (cartoon) face; unverifiable faces must not be touched | Animate everything and trust the check |
| 44 | 2026-12-17 | Measured on RTX 3050 6 GB: `ti2v_2_2_fastwan`, 81 frames (3.4 s) ≈ **190 s** incl. model load, **1.9 GB VRAM peak** (profile 4 offloads to RAM). Output follows the photo's shape (e.g. 544x736) | Final films with 2 AI clips take ~7–15 min; previews stay template-only | — |
| 45 | 2026-12-17 | Voice-over = **Piper TTS** (CPU, offline). Voices: en `en_GB-alba-medium` (CC BY 4.0), hi `hi_IN-priyamvada-medium` (**CC BY-NC-SA — non-commercial**) | Free, fast, Hindi available. ⚠️ Before paid credits launch, swap the Hindi voice for one with a commercial licence (check IIT-M IndicTTS `hi_IN-rohan` licence) | Coqui XTTS (non-commercial licence, GPU-heavy), cloud TTS (paid) |
| 46 | 2026-12-17 | Greeting card = first photo + recipe title, 1080x1350 PNG, made with every final film | Pillow can't shape Hindi on Windows; FFmpeg drawtext can. No image model: keeps the GPU for video and faces untouched | Local image model (VRAM, slow, face risk) |
| 47 | 2026-12-17 | New nullable model fields are added to existing tables automatically at start (`add_missing_columns`), safe if API + worker start together | No migration tool needed for additive changes yet | Alembic now |
| 48 | 2026-12-17 | Own accounts: email + **scrypt** password hash (stdlib) + **JWT** (PyJWT, HS256, 7 days); secret from .env or random in data/db | Free, offline, testable; no vendor lock-in. Supabase Auth stays an option for OTP/social login later | Supabase Auth now (extra setup, email limits on free tier) |
| 49 | 2026-12-17 | Credits: free film = photo motion + watermark; AI motion = 10 credits, reserved at choose, released if no AI motion happened; 20 sign-up credits; 5 films/day; mock purchases only (refused in prod) | Owner's business model; fair to users; no real money yet | Charge per preview |
| 50 | 2026-12-17 | Jobs are private: other users get 404 (not 403) | Doesn't reveal which job ids exist | 403 |
| 51 | 2026-12-17 | Worker keeps **one warm WanGP process** (`--serve`), stopped after 10 min idle; WanGP runs with `--vram-allocator default` | Measured: 1st clip 156 s, next 128 s (denoise ~17 s; rest is weight streaming on a 6 GB card). The mmgp allocator DLL is blocked by App Control | New process per clip (+~30 s each) |
| 52 | 2026-12-17 | Keep `--perc-reserved-mem-max 0.25` | Tried 0.45: first clip took 29 min (RAM thrash on 24 GB), warm clip unchanged | 0.45 |
| 53 | 2026-12-17 | API hardening: in-memory per-IP rate limits, `X-Request-ID` on every response, nosniff/no-referrer/DENY headers, 413 on too-big uploads, safe 500s with a reference id | Free, no extra service. Behind nginx (Phase 10) uvicorn must trust `X-Forwarded-For` so limits stay per user; with several API processes limits move to Redis | slowapi package |
