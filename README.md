# PN Studio AI

**Your moments, alive.** A self-hosted AI video generator for family occasions. It is the AI engine behind
the *Moments & Memories* app.

Upload family photos, pick an occasion (Anniversary, Birthday, Diwali, Eid, Christmas, Raksha Bandhan…), and get
short videos, reels and memory films. Faces stay real: the AI only adds gentle motion, effects, music and text.

- 100% free stack: open-source models (WanGP) + FFmpeg on our own GPU; Supabase free tier for the database.
- Status: **Phase 0 – Foundation**. See [docs/ROADMAP.md](docs/ROADMAP.md).

## Quick start (Windows, PowerShell)
```powershell
python scripts/check_system.py          # check GPU, tools, disk
powershell -ExecutionPolicy Bypass -File .\scripts\setup_backend.ps1   # create .venv + install backend
.\.venv\Scripts\python scripts\set_db_password.py   # asks Supabase DB password (hidden), saves .env, tests connection
powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1       # API on http://127.0.0.1:8000
```
Open http://127.0.0.1:8000/api/v1/health or the interactive docs at http://127.0.0.1:8000/docs.

## Tests
```powershell
.\.venv\Scripts\python -m pytest backend
.\.venv\Scripts\ruff check backend
```

## Docs
[Blueprint](docs/BLUEPRINT.md) · [Roadmap](docs/ROADMAP.md) · [Progress](docs/PROGRESS.md) ·
[Decisions](docs/DECISIONS.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) ·
[Safety](docs/SAFETY.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Glossary](docs/GLOSSARY.md)

## Licence
Proprietary, all rights reserved. See [LICENSE](LICENSE).
