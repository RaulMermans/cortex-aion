# ADR-012: Read-only operational monitoring, evidence provenance and future Azure telemetry providers

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-003, ADR-004, ADR-006, ADR-008

## Context

Sprint 07 must show where workspace data comes from, how it was processed, whether quality expectations hold, and which published capabilities depend on it — without becoming Azure Data Factory, Databricks, or an observability platform.

## Decision

1. **Observe, do not execute.** Pipeline definitions are an application catalog. They do not grant permission to start, retry, cancel or schedule work. Azure remains the execution engine.
2. **Evidence provenance is independent of operation status.** Vocabulary: `locally_observed`, `historical_documented`, `synthetic_demonstration`, `verified_live`, `unavailable`. A historical success does not mean the pipeline is currently healthy. A synthetic failure is not an incident. `verified_live` is reserved for authorized external telemetry and is unused while Azure is unconnected.
3. **Reuse existing records.** Profiles, contract validations, dataset versions and published ontology revisions remain authoritative. Operational tables store catalog metadata, documented/synthetic run evidence, freshness policies and alert acknowledgements only.
4. **Typed telemetry provider.** `OperationsTelemetryProvider` exposes list/get pipelines, runs, topology, lineage, quality observations and provider health. The local composite implementation serves Sprint 07. An unconnected Azure Monitor stub returns empty live telemetry so adapters can be added later without redesigning the UI. No Azure SDK is added for speculation.
5. **Alerts are derived.** Stable identities are hashed from workspace, category, resource and evidence. Acknowledgement does not resolve the condition. Evaluation happens on request; there is no background monitor or notifier.

## Alternatives

- Start ADF/Databricks from the app — rejected (Track A boundary).
- Event-sourced observability stack — rejected (overengineering for local development).
- Infer physical lineage from entity mappings — rejected (semantic mapping is not processing).

## Consequences

Pipelines and Data Quality modules are operational for local, historical and synthetic evidence. Live Azure monitoring remains unavailable and must be labelled as such.
