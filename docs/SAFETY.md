# Safety, Privacy & Legal

## Faces stay real
- Never swap or change faces. AI adds only gentle motion, scenes, effects, music, text.
- User photo is always the first frame of an AI clip.
- Face-similarity check on every AI clip (OpenCV YuNet + SFace, cosine ≥ 0.45 on the *worst* sampled frame); retry with a new seed (max 2) or fall back to non-AI (Ken Burns) if a face drifts.
- **Only photos with a clearly detectable face are animated by AI** — a face we can't find can't be verified, so those photos keep the safe photo motion (decided before any GPU time).
- No face checker available → no AI clips at all.
- Prompts always end with frame rules ("nothing new enters the frame, no extra people or hands") + the occasion's safety suffix. Reason: the first real GPU test (2026-12-17) invented a hand reaching into a cartoon photo.
- Every AI-touched video is labelled "AI-generated motion" in the app and carries `pn_ai_generated=true` in its file metadata.
- Disclosure: AI motion is made locally with the open-source **WanGP** engine (github.com/deepbeepmeep/Wan2GP), as its terms ask — shown in the web studio footer.

## Consent
- Consent checkbox required for every job: "I have permission from everyone in these photos to create this video."
- Store the consent timestamp on the Job.

## Blocked content
- Nudity / sexual content, violence.
- Photos of famous people / politicians (basic check + terms of use).
- Misleading use (e.g. fake events, impersonation).
- Photos of minors allowed **only** in family-occasion templates — no other use.

## Labelling
- Visible "AI-generated / Made with PN Studio AI" label on every final video page.
- Metadata tag in output files.

## Data retention
- Auto-delete uploads and outputs after N days (config: 7 in dev, 30 in prod). Users can delete any time.
- Strip EXIF GPS from every upload.

## Repo hygiene (PUBLIC repo)
- No secrets, model weights, user photos, generated media, databases or logs in git.
- No real people in tests — only generated sample images (`scripts/make_sample_photos.py`).

## Before public launch — legal review required
- Indian IT Rules (AI-generated content labelling).
- Digital Personal Data Protection Act, 2023 (DPDP) — personal data, consent, deletion.

## Accounts (Phase 8)
- Passwords are stored only as salted scrypt hashes; never logged. Login errors never say whether an email exists.
- Login tokens are signed (HS256) with a secret from `.env` (`PN_JWT_SECRET`) or a random one in git-ignored `data/db/`.
- Users only ever see their own jobs and files (file links are signed per file).
- "Buy credits" is a mock in dev and refused when `PN_ENV=prod` — no real payment code exists yet.
