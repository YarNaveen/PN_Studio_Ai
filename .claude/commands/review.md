---
description: Review the current phase's changes and fix important issues
---
Review the code changed in this phase (`git diff main...HEAD` plus uncommitted changes) for:
- Bugs and edge cases
- Security (secrets, path traversal, upload validation, auth)
- Windows + Linux compatibility (pathlib, no hard-coded backslashes, no Windows-only libs in core)
- VRAM safety (one GPU job at a time, OOM handling, freeing VRAM)
- Missing tests (and tests that wrongly need the GPU)

List the issues ranked by importance, then fix the important ones, re-run tests and lint, and log the result in `docs/PROGRESS.md`.
