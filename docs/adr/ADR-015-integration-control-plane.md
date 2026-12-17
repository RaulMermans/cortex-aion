# ADR-015: Application-owned Integration Control Plane

- Status: Accepted
- Date: 2026-12-17
- Relates to: ADR-001, ADR-003, ADR-004, ADR-006, ADR-008, ADR-012, ADR-014

## Context

Sprint 09C must connect authorized Azure data providers without turning Cortex Aion into a lakehouse, catalog, or orchestrator. Existing Data Hub descriptors and Operations stubs could not express verification, resource scope, kill-switch disablement or audit independently of Azure IAM.

## Decision

1. **Three layers.** Operator-owned trusted bindings (environment or builtin ids), workspace connection settings (name, enabled, authorized resources, agent access), and application authorization (membership, capabilities, budgets). Workspace users cannot enter arbitrary URLs or credentials.
2. **Adapters, not platforms.** Databricks SQL, Unity Catalog, ADLS Gen2 and Data Factory are thin, read-only adapters. Official REST/SDK calls happen only when `CORTEX_LIVE_INTEGRATIONS=1`. Synthetic and local adapters exist for offline development and are labelled.
3. **Observed readiness.** Status is `unverified`, `operational`, `degraded`, `unavailable` or `disabled`. It changes only after an actual adapter observation. Configuration persistence is not connectivity.
4. **Reuse existing business contracts.** Semantic query, dataset registration and operational observations feed Intelligence, Data Hub and Operations. Agent tool names stay unchanged. Agent access is an explicit connection flag plus existing tool authorization.
5. **No silent fallback.** Live adapters fail explicitly when disabled, unauthorized, out of scope or compute-stopped. Synthetic fixtures never substitute for Azure.

## Alternatives

- Infer live connectivity from environment variables — rejected (unverified configuration).
- Allow user-supplied connection strings in the UI — rejected (secret and SSRF risk).
- Auto-start SQL warehouses on verify — rejected (cost and Track A boundary).
- Duplicate Unity Catalog in SQLite — rejected (application registry is authorization and provenance only).

## Consequences

Connections are first-class application state (migration `0010`). Live Azure acceptance remains pending until the operator identity performs a verified read. Sprint 10 still owns write actions and approvals.
