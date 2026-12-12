# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 05 — Business Intelligence Engine (DoD met; remote CI success on `1d4d7c4`, runs 48955774234 / 48955790913)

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
- Baseline: `origin/main` `bfb8df9` / Sprint 04 CI `48954162298`.
- Remote CI: implementation `1d4d7c4`, push run 48955774234 and PR run 48955790913, backend/frontend/smoke success.

## Remaining

- Review / merge PR #7 (do not merge without authorization).
- Sprint 06 implementation (do not start here).

## Blockers

None local.

## Next action

Review this branch / PR. Then execute Sprint 06 per `docs/sprints/SPRINT_06_CRM_EXPLORER.md`.
