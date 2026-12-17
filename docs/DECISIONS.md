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
