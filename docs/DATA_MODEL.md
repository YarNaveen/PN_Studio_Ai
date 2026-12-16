# Data Model (SQLModel)

> Status: **planned** — built in Phase 5 (CreditLedger/User used from Phase 8).

## User (later; a single "local" user for now)
id, name, email, created_at, plan, credit_balance

## Job
id (uuid), user_id, occasion, title_text, names, date_text, language (`en`/`hi`), duration (15/30/60/90),
aspect (`9:16`, `16:9`, `1:1`), style_pref, status, progress (0–100), preview_round (0–2),
chosen_option (`A`/`B`/null), consent_at, error_message, created_at, updated_at

## Asset
id, job_id, kind (`photo`/`music`/`voice`), path, width, height, has_face, order_index

## Render
id, job_id, kind (`preview`/`final`), option (`A`/`B`), status, path, thumbnail_path, duration_s,
resolution, engine_used, gpu_seconds, face_score, created_at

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
