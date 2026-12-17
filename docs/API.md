# API v1

> Status: **built (Phase 5)**. Interactive docs while the server runs: http://127.0.0.1:8000/docs

Base URL (dev): `http://127.0.0.1:8000/api/v1`

**Auth:** header `X-API-Key: <PN_API_KEY from .env>`.
- Dev with no key set (empty or the `change-me...` placeholder) → no key needed (API listens on 127.0.0.1 only).
- `PN_ENV=prod` with no key → every protected call returns 503 (fails closed).
- `/health` and `/files/...` need no key (files use signed links instead). Later: JWT user login, added without breaking endpoints.

**Errors:** `{"detail": "<friendly message>"}` — 422 bad input, 404 not found, 409 not allowed right now, 401 wrong key.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | App, DB (postgres/sqlite), GPU (name, free VRAM), queue length |
| GET | `/templates` | Occasions (EN/HI names, styles), durations, aspects, languages, upload limits |
| POST | `/jobs` | Multipart upload → new job (auto-queues preview round 1) |
| GET | `/jobs?limit=20&offset=0` | List jobs, newest first |
| GET | `/jobs/{id}` | Status, progress %, message, queue position, previews (A/B), final |
| POST | `/jobs/{id}/preview` | Queue a preview round (only if `auto_preview=false` was used) |
| POST | `/jobs/{id}/reject` | Neither preview liked → next round with 2 new styles (max 2 rounds) |
| POST | `/jobs/{id}/choose` | Body `{"option": "A"}` or `"B"` → queue the final video |
| POST | `/jobs/{id}/cancel` | Cancel (a running job stops at its next step) |
| GET | `/files/{path}?exp=&sig=` | Signed, expiring (6 h) link to a preview/final video or thumbnail |
| GET | `/admin/stats` | Jobs by status, last 24 h, avg GPU seconds per final, AI failure rate, face-drift fallbacks |

## POST /jobs (multipart form)
| Field | Rule |
|---|---|
| `photos` (repeat) | 2–10 files, JPG/PNG/WEBP, ≤ 15 MB, ≥ 256 px. Real format checked by decoding. Saved as upright JPEG with **all metadata removed (GPS stripped)** |
| `occasion` | id from `/templates` (e.g. `birthday`, `diwali`) |
| `consent` | must be `true` — user may use these photos |
| `title_text`, `names`, `date_text` | optional, ≤ 120 chars, newlines removed |
| `language` | `en` \| `hi` \| `both` |
| `duration` | 15 \| 30 \| 60 \| 90 |
| `aspect` | `9:16` \| `16:9` \| `1:1` |
| `auto_preview` | default `true` |

## Job status flow
```
uploaded → queued_preview → rendering_preview → awaiting_choice
         → queued_final → rendering_final → done
awaiting_choice --reject--> queued_preview (max 2 rounds, then closed_no_choice)
any → failed | cancelled ; old jobs → expired (files deleted after 7 days dev / 30 days prod)
```
The worker (`python -m pn_studio.worker`) takes one job at a time from this DB queue.

## Example (PowerShell)
```powershell
# health
curl.exe http://127.0.0.1:8000/api/v1/health
# new job with two photos (add -H "X-API-Key: <key>" if PN_API_KEY is set)
curl.exe -F "photos=@data\temp\samples\sample_01.jpg" -F "photos=@data\temp\samples\sample_02.jpg" `
  -F occasion=birthday -F consent=true -F names=Asha http://127.0.0.1:8000/api/v1/jobs
# check it (status, progress, preview links)
curl.exe http://127.0.0.1:8000/api/v1/jobs/<id>
# pick option A -> final video
curl.exe -H "Content-Type: application/json" -d '{\"option\":\"A\"}' http://127.0.0.1:8000/api/v1/jobs/<id>/choose
```
