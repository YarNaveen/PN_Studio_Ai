# API v1

> Status: **planned**. Only `/health` is built in Phase 0; the rest arrives in Phase 5. Examples are filled in when each endpoint exists.

Base URL (dev): `http://127.0.0.1:8000/api/v1`
Auth (now): header `X-API-Key: <value from .env>`. Later: JWT user login, added without breaking endpoints.

| Method | Path | Purpose | Phase |
|---|---|---|---|
| GET | `/health` | App, DB, GPU (name, free VRAM), queue length | 0 (basic), 5 (full) |
| GET | `/templates` | Occasions, styles, durations | 5 |
| POST | `/jobs` | Multipart: `photos[]` (2–10), occasion, title_text, names, date_text, language, duration, aspect, consent=true → job id | 5 |
| POST | `/jobs/{id}/preview` | Queue a preview round | 5 |
| GET | `/jobs/{id}` | Status, progress, renders (preview A/B URLs, final URL), errors | 5 |
| POST | `/jobs/{id}/choose` | `{"option": "A"|"B"}` → queue final | 5 |
| POST | `/jobs/{id}/reject` | New preview round (max 2) | 5 |
| POST | `/jobs/{id}/cancel` | Cancel job | 5 |
| GET | `/jobs` | List (paginated) | 5 |
| GET | `/files/{path}` | Serve previews/outputs; no listing; path-traversal safe | 5 |
| GET | `/admin/stats` | Jobs/day, avg GPU s per render, failure rate, face-drift rate | 5 |

## Upload limits
Max 10 photos, 15 MB each, jpg/png/webp (+heic if a clean library exists). Auto-convert to jpg, auto-rotate by EXIF, strip GPS.

## Example (Phase 0)
```powershell
curl http://127.0.0.1:8000/api/v1/health
# {"status":"ok","app":"PN Studio AI","version":"0.0.1",
#  "db":{"ok":true,"kind":"postgres","error":null},          # "sqlite" if DATABASE_URL is empty
#  "gpu":{"name":"NVIDIA GeForce RTX 3050 6GB Laptop GPU","vram_total_mb":6144,"vram_free_mb":3350,"driver":"610.91"},
#  "queue_length":0}
# status = "degraded" when the database cannot be reached.
```
