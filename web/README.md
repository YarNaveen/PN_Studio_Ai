# web/ — PN Studio web studio

React 19 + Vite 8 + TypeScript + Tailwind 4. Talks to the FastAPI backend through the Vite proxy (`/api` → `http://127.0.0.1:8000`).

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_web.ps1   # once: npm ci + build check
powershell -ExecutionPolicy Bypass -File .\scripts\start_dev.ps1   # API + worker + web
# open http://localhost:5173
```

Pages: Home (`/`), Make a film (`/create`), job page with progress → A/B previews → film (`/jobs/:id`), My videos (`/videos`), Admin (`/admin`).

If `PN_API_KEY` is set in the root `.env`, put the same value in `web/.env.local` as `VITE_PN_API_KEY` (local dev only — real user login comes in Phase 8).

Look: peacock `#0F5257`, marigold `#F0A202` (progress, focus), rani `#B0186A` (only the "AI-generated" mark), cool paper `#F5F8F7`. One typeface, **Mukta** (free, covers English + Hindi), so both languages share one voice.
