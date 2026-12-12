# ADR-009: Application-level business ontology, versioned dataset mappings and semantic execution boundaries

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-007, ADR-008

## Context

Sprint 04 must let operators declare what registered datasets mean as business objects without copying enterprise records into SQLite or introducing a graph database. Dataset columns already have stable IDs per version. Future BI (Sprint 05) and Foundry tools need a published semantic contract, not a mutable draft.

## Decision

1. **Application ontology only.** Entity types, properties, relationships and metric *definitions* live in SQLite as workspace-scoped metadata. They do not store source rows. Azure remains the data execution engine; Foundry remains the agent execution engine.
2. **Mappings pin workspace, dataset, version and column IDs.** A newer dataset version does not rewrite published meaning. Compatibility uses existing schema comparison. Operators migrate mappings explicitly.
3. **One working draft plus immutable published snapshots.** Future analytics and agents consume a selected published revision. Draft edits are not the consumption default.
4. **Validation is honest.** Structural, mapping and data checks are separate. Unavailable or unconnected data is `unavailable`, never a pass. Unknown declared source types are not treated as successful type confirmation.
5. **Metrics are definitions.** Aggregation vocabulary is closed (`count`, `count_distinct`, `sum`, `average`, `min`, `max`). No formula language. Execution belongs to Sprint 05.

## Alternatives

- Graph database — rejected (new infrastructure, out of Track C).
- Bind mappings to column names only — rejected (schema drift silently changes meaning).
- Auto-promote potential identifiers — rejected (identity must be explicit).

## Consequences

React Flow visualizes entity types, not records. Horizon seeds a validated local ontology; RetailSur seeds a draft over registered-not-connected descriptors. `@xyflow/react` is a frontend dependency for the graph canvas.
