# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 03 — Data Hub (**complete**; remote CI inspected, success)

## Current task

Handoff. Next implementation sprint is 04 (Business Ontology), not started.

## Decisions

- SQLite metadata + bounded files (ADR-008).
- Data Hub does not require Azure; NYC 311 is not a Data Hub source.
- RetailSur descriptors historical; Horizon synthetic via generic ingestion.

## Completed

- Data Hub API, storage, UI, seeds, tests, docs, evidence.
- Local verification: pytest 53 passed; lint/typecheck/build; Playwright 16 passed.
- Remote CI on `99edb59`: GitHub Actions `ci` **success** — PR run [48948581991](https://github.com/RaulMermans/cortex-aion/actions/runs/48948581991) and push run [48948573533](https://github.com/RaulMermans/cortex-aion/actions/runs/48948573533). Jobs: backend, frontend, smoke.

## Remaining

- Human review / merge of PR #4.
- Sprint 04 implementation (do not start here).

## Blockers

None. PR awaits review (not merged).

## Next action

Review and merge PR #4. Then execute Sprint 04 per `docs/sprints/SPRINT_04_ONTOLOGY.md`.
