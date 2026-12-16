# Glossary (simple words)

| Term | Meaning |
|---|---|
| **GPU** | The graphics card. AI models run on it because it does many small maths operations at once. Ours: RTX 3050 6 GB. |
| **VRAM** | The GPU's own memory. AI models must fit in it. We have 6 GB — small, so we use small models and low resolution. |
| **CUDA** | NVIDIA's software that lets programs (like PyTorch) use the GPU. |
| **OOM (out of memory)** | The model needed more VRAM than we have. We retry with a smaller setting. |
| **i2v (image-to-video)** | An AI model that takes one photo and makes a short moving clip from it. |
| **t2v (text-to-video)** | AI that makes a video from text only. We don't use it for faces. |
| **WanGP** | Free open-source app that runs Wan / LTX video models on low-VRAM GPUs. Our AI engine. |
| **Steps** | How many times the AI refines a clip. More steps = better but slower. |
| **Seed** | A number that controls the AI's randomness. Same seed = same result; new seed = different try. |
| **LoRA** | A small add-on file that teaches a big model a style or trick without retraining it. |
| **Ken Burns effect** | Slow zoom/pan over a still photo. No AI, faces untouched. Our safe fallback. |
| **FFmpeg** | Free command-line tool that cuts, joins, resizes and adds text/music to video. |
| **Face similarity / embedding** | A list of numbers describing a face. Compare two lists → how alike two faces are (0 to 1). |
| **Queue** | A waiting line of jobs. The worker takes one at a time. |
| **Worker** | A background program that takes jobs from the queue and renders them. |
| **API** | The "menu" of URLs the app and website use to talk to the backend. |
| **Endpoint** | One item on that menu, e.g. `GET /api/v1/health`. |
| **Webhook** | A URL another service calls to tell us something happened (e.g. "payment done"). |
| **Polling** | The website asking "is it done yet?" every few seconds. |
| **venv (virtual environment)** | An isolated Python install (`.venv`) so different projects' libraries don't clash. |
| **Supabase** | Free hosted PostgreSQL database (+ login system we may use later). We use its free tier. |
| **Connection pooler** | A middle-man that shares database connections. Supabase's "Session pooler" URL is the one that works on our network. |
| **CI** | Automatic checks (lint + tests) GitHub runs on every push. |
| **Lint** | Automatic check for code mistakes and style. We use ruff. |
| **Pre-commit hook** | Checks that run automatically before each `git commit`. |
| **LUT** | A colour-grade file (e.g. "warm", "vintage"). |
| **Watermark** | Small logo/text on the video (free tier and previews). |
| **EXIF** | Hidden data inside a photo (camera, date, GPS location). We remove GPS. |
| **Docker** | Packs the app and everything it needs into a box that runs the same on any server. |
