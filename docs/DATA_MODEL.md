# Data Model (SQLModel)

> Status: **built (Phase 5)** in `backend/pn_studio/db/models.py`. CreditLedger/User are used from Phase 8.
>
> Tables are named `pn_*` (e.g. `pn_jobs`) so they never clash with other apps in the same Supabase database.
> They are created at API/worker start (`init_db`, create-if-missing) with **Row Level Security ON and no policies**:
> only our backend (database owner) can use them, not Supabase's public REST API. Times are stored as UTC.
> Paths are stored relative to `data/` (e.g. `previews/<job>/preview_r1_A.mp4`).

## User (later; a single "local" user for now)
id, name, email, created_at, plan, credit_balance

## Job
id (uuid), user_id, occasion, title_text, names, date_text, language (`en`/`hi`), duration (15/30/60/90),
aspect (`9:16`, `16:9`, `1:1`), style_pref, status, progress (0–100), preview_round (0–2),
chosen_option (`A`/`B`/null), chosen_style, progress_message, seed, consent_at, error_message, created_at, updated_at

## Asset
id, job_id, kind (`photo`/`music`/`voice`), path, width, height, has_face, order_index

## Render
id, job_id, kind (`preview`/`final`), option (`A`/`B`), preview_round, style, status, path, thumbnail_path, duration_s,
resolution, engine_used, ai_clips, ai_fallbacks, gpu_seconds, face_score (worst clip), created_at

## ModelRun (cost / performance log)
id, render_id, engine, model_name, seconds_requested, gpu_seconds, vram_peak_mb, seed, success, error

## CreditLedger (stub, disabled until Phase 8)
id, user_id, change, reason (`purchase`/`reserve`/`release`/`spend`/`refund`), job_id, created_at

## Job status flow
```
created → uploaded → queued_preview → rendering_preview → awaiting_choice
        → queued_final → rendering_final → done
any → failed | cancelled
awaiting_choice --reject--> queued_preview   (max 2 rounds, then → closed_no_choice)
```
