# Sprint 09C — Enterprise Integration Control Plane

## Objective

Add a governed, workspace-scoped Integration Control Plane so authorized Azure and local providers can be configured, verified, discovered and reused by existing business services — without changing agent tool names or becoming a second data platform.

## Scope

- Persistent connection registry, operator bindings and workspace authorization.
- Lightweight adapters: Databricks SQL, Unity Catalog, ADLS Gen2, Data Factory, local files, labelled synthetic fixtures.
- On-demand verification, authorized discovery, dataset registration, bounded semantic query, ADF observations.
- Connections UX, Data Hub/shell density improvements.
- Targeted Sprint 09B security corrections (turn deadline, context budget, toolset authorization, event order, tool-result size).

## Dependencies

Sprint 09B tool dispatch. Operator-side Azure permissions (Track A). Live Azure reads remain pending until a verified application identity exercises them.

## Constraints

Reuse `query_metric`, `inspect_dataset` and operations tools. Do not add workspace-specific agent logic. Configuration is not connectivity. Saving a connection does not start warehouses. Offline processes never auto-trigger Azure compute. `CORTEX_LIVE_INTEGRATIONS` stays off by default.

## Exclusions

Write tools, lakehouse redesign, unrestricted SQL, public deployment, Azure provisioning, Foundry publication, Sprint 10 action approvals, full OS redesign (Sprint 11B).
