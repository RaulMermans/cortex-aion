# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 04 — Business Ontology Engine (complete and merged)

## Current task

Handoff. Next implementation sprint is 05 (Business Intelligence), not started.

## Decisions

- Application-level ontology in SQLite (ADR-009). No graph database.
- Mappings pin dataset version and column IDs.
- Published revisions are immutable snapshots; consumers should not use the draft.
- Horizon seeded as a validated local ontology; RetailSur is a grounded draft.
- Lean testing policy: critical behaviours only.

## Completed

- Ontology persistence, validation, revisions, semantic context API, graph UI.
- Parquet metadata/row-limit hardening before materializing records.
- Local verification: pytest 58 passed; lint/typecheck/build; Playwright ontology + existing smoke.
- Evidence: `evidence/sprint-04/` and `docs/sprints/SPRINT_04_COMPLETION_REPORT.md`.
- PR #5 merged as `bfb8df9`. Implementation head `fee8aa3`.
- Inspected remote CI on `fee8aa3`: PR run `48954162298` success; push run `48954150789` success (`backend`, `frontend`, `smoke`).

## Remaining

- Sprint 05 implementation (do not start here).

## Blockers

None.

## Next action

Start Sprint 05 only when that sprint is authorized. Consume published ontology revisions and metric definitions; do not rebuild the semantic layer.
