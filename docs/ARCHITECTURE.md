# Architecture

> Status: design (from blueprint §5). Updated as each phase is built.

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

## Swap-able interfaces
| Interface | Now | Later |
|---|---|---|
| `VideoEngine.animate(image, prompt, seconds, resolution, seed) -> clip_path` | `local_wangp.py` | `cloud_provider.py` (premium, off by default) |
| `ImageEngine.generate(prompt, refs, size) -> image_path` | `image_pillow.py` | local image model |
| `TTSEngine.speak(text, language, voice) -> audio_path` | — | `tts_local.py` |
| `TemplateEngine.build_reel(spec) -> video_path` | `template_ffmpeg.py` | — |
| Queue | DB table | Redis + RQ/Celery |
| Storage | local `data/` | S3 / Cloudflare R2 |
| DB | SQLite | PostgreSQL |

Tests use `mock_engine.py` — no GPU needed. Engine choice comes from `config/settings.yaml`.

## Processes (dev)
- `uvicorn` API (port from settings)
- `worker.py` (one job at a time)
- Vite dev server for `web/`
- WanGP runs in its own Python env, called by `local_wangp.py`
