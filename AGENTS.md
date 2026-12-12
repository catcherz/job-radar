# Agent instructions

Read [README.md](README.md), [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [DECISIONS.md](DECISIONS.md) and [BACKLOG.md](BACKLOG.md) before changing this repository. Inspect the current main branch and relevant recent commits; code and verified workflow results take precedence over stale documentation.

## Working rules
- Preserve the English dashboard, existing architecture, user decisions and search budget unless the maintainer explicitly requests a change.
- Treat fit scores as heuristic, not hiring probabilities. Never invent vacancy availability, eligibility, or mandatory requirements.
- Prefer original employer/portal links. Keep uncertain availability or eligibility in Human Verification; reserve rejection for explicit mismatches or known unavailable links.
- Do not silently relax the agreed screening rules, broaden job tracks, or add paid API calls. Distinguish search, deployment and snapshot reload.
- Add regression tests for user-reported examples and adjacent valid cases; avoid hardcoding general behavior to specific titles.
- Run `python -m unittest -v test_collect` and, for UI changes, `python test_ui.py` with Playwright/Chromium installed. Check `python build_site.py` against the existing snapshot. Report actual results and failures; do not claim tests were run if they were not.
- Do not run live collection or manually dispatch a search for a documentation or UI-only task. Avoid unnecessary paid requests.
- The repository and dashboard are public. Never commit personal identities, CVs, contact details, private chat archives, API keys, or browser decision backups. Keep `SERPAPI_KEY` in GitHub Actions secrets.
- After substantive changes, update the relevant context, decisions and backlog entries with commit references, verification status and unresolved work.

## Handover
When starting a new chat, provide the repository URL and ask the agent to read these four documents plus the current code. Record verified facts separately from proposed work and unknown historical context. Do not copy private conversation exports into this public repository.
