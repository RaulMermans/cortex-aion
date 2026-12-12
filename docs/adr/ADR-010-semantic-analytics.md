# ADR-010: Published semantic revision consumption, bounded analytical execution and future Azure aggregation

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-003, ADR-008, ADR-009

## Context

Sprint 04 stores metric *definitions* and immutable ontology snapshots. Sprint 05 must execute those definitions without treating the working draft as published meaning, without building a warehouse, and without pretending Azure is connected.

## Decision

1. **Published snapshots are the semantic source.** Analytics and `/ontology/context` consume a selected `OntologyRevision` JSON snapshot. Draft edits do not change published meaning. Live dataset *availability* is resolved separately from the snapshot.
2. **One mapped entity dataset per metric.** Execution follows workspace → published revision → metric → entity → pinned dataset version → authorized provider. No cross-entity joins.
3. **Local bounded provider now; Azure later.** The first provider loads already-authorized local records through the Data Hub. `databricks_sql` and `azure_aggregates` exist as explicit unavailable contracts. Structured `AnalyticalQuery` / `AnalyticalResult` payloads are the future Foundry tool surface.
4. **Honest numeric semantics.** Counts, distinct counts and Decimal monetary aggregates honour metric filters, null treatment, mixed-currency refusal, and undefined averages. Missing time buckets are omitted, not filled with zero. Week buckets are ISO weeks (Monday start) using the source calendar date; no workspace timezone is invented.
5. **Saved views store configuration.** They pin an ontology revision and query JSON, not copies of enterprise rows.

## Alternatives

- Execute the working draft — rejected (unpublished meaning would leak).
- Spark/SQL in-process — rejected (Track A owns large aggregation).
- Hardcoded Horizon/RetailSur widgets — rejected (dataset-agnostic OS).

## Consequences

Intelligence and Overview call the same engine. RetailSur remains unavailable until a connected provider and executable definitions exist. Incomplete (`definition_only`) metrics never execute.
