# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 06 — CRM Intelligence & Enterprise Entity Explorer (complete locally; PR next)

## Current task

Handoff after PR. Next implementation sprint is 07 (Data Operations), not started.

## Decisions

- Read-first explorer over published revisions only (ADR-011).
- Module id `customers` retained; display name **Entities**.
- SQLite stores segments and presentation prefs, not source records.
- One-hop declared relationships; Intelligence reused for contextual metrics.
- Historical RetailSur placeholders stay non-executable by workspace + slug, without reading draft metric rows.

## Completed

- Sprint 05 baseline `8668cb0`; merge CI `48962621770` success.
- Pre-flight semantic/analytical corrections.
- Entity API, explorer UI, segments, search, agent context.
- Local verification: pytest 67 passed; lint/typecheck/build; Playwright 23 passed including two Entity Explorer journeys.
- Evidence: `evidence/sprint-06/` and `docs/sprints/SPRINT_06_COMPLETION_REPORT.md`.

## Remaining

- Inspect remote CI after the PR is opened.
- Sprint 07 implementation (do not start here).

## Blockers

None.

## Next action

Start Sprint 07 only when that sprint is authorized. Consume published entity records; do not rebuild the explorer.
