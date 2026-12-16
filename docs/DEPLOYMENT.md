# Deployment

> Status: **planned** — Phase 10.

## Dev (now)
Windows 11 laptop (RTX 3050 6 GB). Run via `scripts/start_dev.ps1` (API + worker + web dev server).

## Production (later)
- Rented Linux GPU server, same code in Docker.
- `docker/`: `Dockerfile.backend`, `Dockerfile.web`, `docker-compose.yml` (backend, GPU worker, web, nginx).
- Nginx reverse proxy + HTTPS.
- Switch via config: SQLite → PostgreSQL, DB queue → Redis, local storage → S3 / Cloudflare R2.
- Optional cloud premium engine (disabled by default).
- API guide for the M&M mobile app.
