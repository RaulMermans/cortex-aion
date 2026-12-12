# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 07 — Data Operations Center (complete locally; PR pending CI inspection)

## Current task

Handoff. Next implementation sprint is 08 (Investigations), not started.

## Decisions

- Read-only operational catalog (ADR-012). No pipeline execution.
- Evidence provenance is separate from run status.
- Quality Center reuses Data Hub contracts and profiles.
- `data.operations` no longer gates Pipelines/Quality on Azure connectivity.

## Completed

- Related-record unavailable/direction/cardinality corrections.
- Operational models, migration `0006_operations`, seed of RetailSur historical and Horizon local/synthetic evidence.
- Pipelines, Quality, Lineage UIs.
- Lean tests: 5 operations scenarios; two Playwright journeys.
- Docs and ADR-012.

## Remaining

- Sprint 08 implementation (do not start here).
- Remote CI inspection after push.

## Blockers

None.

## Next action

Start Sprint 08 only when authorized. Consume `GET .../operations/context`; do not rebuild operational services.
