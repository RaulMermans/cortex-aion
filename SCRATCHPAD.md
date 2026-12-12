# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 08 — Business Investigations & Decision Center (complete locally; PR pending CI inspection)

## Current task

Handoff. Next implementation sprint is 09 (Aion Agent Experience), not started.

## Decisions

- Generic workspace investigations (ADR-013). NYC 311 stays on legacy routes only.
- Evidence snapshots are server-resolved, immutable and size-bounded.
- Decisions do not execute actions. Foundry remains `not_configured`.
- Operations seeding is one-time for modules (`ops_modules_initialized`). Investigation seed is idempotent by seed_key.

## Completed

- Sprint 07 lineage, published-mapping alerts, external provenance and non-destructive module seeding.
- Investigation models, migration `0007_investigations`, lifecycle, evidence, hypotheses, findings, decisions, follow-ups, activity, reports, agent context.
- RetailSur historical coverage and Horizon Quality Issues demonstration investigations.
- Investigations Hub, workspace, evidence inspector, shared attach dialog.
- Lean tests: 5 investigation scenarios; two Playwright journeys.

## Remaining

- Sprint 09 implementation (do not start here).
- Remote CI inspection after push.
- Azure public demo is Sprint 12 planning only.

## Blockers

None.

## Next action

Start Sprint 09 only when authorized. Consume `GET .../investigations/{id}/context`; do not build a local agent runtime.
