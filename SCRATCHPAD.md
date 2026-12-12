# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 03 — Data Hub (**local DoD met**; remote CI not inspected)

## Current task

Handoff. Next implementation sprint is 04 (Business Ontology), not started.

## Decisions

- SQLite metadata + bounded files (ADR-008).
- Data Hub does not require Azure; NYC 311 is not a Data Hub source.
- RetailSur descriptors historical; Horizon synthetic via generic ingestion.

## Completed

- Data Hub API, storage, UI, seeds, tests, docs, evidence.
- Local verification: pytest 53 passed; lint/typecheck/build; Playwright 16 passed.

## Remaining

- Inspect GitHub Actions after push.
- Sprint 04 implementation (do not start here).

## Blockers

None local.

## Next action

Review this branch / PR. Then execute Sprint 04 per `docs/sprints/SPRINT_04_ONTOLOGY.md`.
