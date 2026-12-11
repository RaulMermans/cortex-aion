# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 01 — OS Foundation (**local DoD met**; remote CI not inspected)

## Current task

Handoff. Next implementation sprint is 02 (multi-workspace), not started.

## Decisions

- FastAPI remains `app/` (compatibility). Next.js OS is `apps/web`.
- Default `CORTEX_MODE=demo`. Azure never falls back to demo.
- AgentProvider is Foundry `not_configured` only.
- Workspaces are a read-only catalog until Sprint 02.
- `project-foundation` global skill was unavailable; sprint brief used instead.

## Completed

- Audit @ `265232f`; baseline 5 tests.
- Documentation OS, ADRs, sprints 01–12.
- Platform API + providers.
- OS shell + NYC 311 investigation.
- DX, Compose, Playwright, CI workflow.
- Local verification: pytest 16 passed; lint/typecheck/build; e2e 5 passed.

## Remaining

- Inspect GitHub Actions after push.
- Live Azure smoke (out of sprint).
- Sprint 02 implementation (do not start here).

## Blockers

None local.

## Verification

See `docs/sprints/SPRINT_01_COMPLETION_REPORT.md` and `evidence/sprint-01/`.

## Next action

Review this branch / PR. Then execute Sprint 02 per `docs/sprints/SPRINT_02_MULTI_WORKSPACE.md`.
