---
description: Plan and build the next unchecked phase from the roadmap
---
1. Read `CLAUDE.md`, `docs/BLUEPRINT.md` (the section for this phase), `docs/ROADMAP.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, and `git status`.
2. Find the first phase in `docs/ROADMAP.md` with unchecked items.
3. Show a short plan (bullets: what will be built, what will be installed, any decision the owner must make with a recommended default). **Ask for OK and wait.**
4. After OK: create branch `phase-N-short-name`, build it following all golden rules in CLAUDE.md. Explain each terminal command in one line before running it.
5. Run it yourself, run tests and lint. Fix failures.
6. Update docs (ROADMAP checkboxes, PROGRESS entry, DECISIONS, API/ARCHITECTURE if changed). Check `git status` for secrets/media before committing. Commit (Conventional Commits) and push.
7. STOP and report: ✅ what was built · 🧪 how to test (copy-paste PowerShell commands + expected result) · ⚠️ known limits · ➡️ next phase.
Do not start the following phase without the owner's OK.
