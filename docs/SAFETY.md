# Safety, Privacy & Legal

## Faces stay real
- Never swap or change faces. AI adds only gentle motion, scenes, effects, music, text.
- User photo is always the first frame of an AI clip.
- Face-similarity check on every AI clip; retry or fall back to non-AI (Ken Burns) if a face drifts.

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
