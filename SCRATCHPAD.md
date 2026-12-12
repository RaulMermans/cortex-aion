# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 05 — Business Intelligence Engine (complete; merging into `main`)

## Current task

Handoff. Next implementation sprint is 06 (CRM explorer), not started.

## Decisions

- Published snapshots only for analytics and semantic context (ADR-010).
- `definition_only` metrics never execute.
- Local bounded provider; Azure/Databricks stubs unavailable.
- Saved views pin ontology revision + query JSON.
- SVG charts; no extra visualization dependency.
- ISO weeks (Monday); source calendar dates.

## Completed

- Semantic corrections, metric engine, Overview KPIs, Intelligence workspace, saved views, export.
- Local verification: pytest 63 passed; lint/typecheck/build; Playwright including two Intelligence journeys.
- Evidence: `evidence/sprint-05/` and `docs/sprints/SPRINT_05_COMPLETION_REPORT.md`.
- Baseline: `origin/main` after Sprint 04 CI record (`e02fda8`).
- Remote CI on `3b42a09`: push run `48956334994` and PR run `48956340900`, backend/frontend/smoke success.

## Remaining

- Sprint 06 implementation (do not start here).

## Blockers

None.

## Next action

Execute Sprint 06 per `docs/sprints/SPRINT_06_CRM_EXPLORER.md` only when that sprint is authorized.
