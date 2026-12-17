# Sprint 09C completion report

Software implementation is **complete for offline contracts**. Live Azure acceptance is **pending** an operator-verified read through the application identity. Do not treat pytest or Playwright as live connectivity.

## Baseline and repository state

- Remote `main` at start: `6113ab4` (PR #24, Sprint 09B).
- Branch: `cursor/feat-sprint-09c-integration-control-plane-fb77`.
- Application version: `0.8.3`.
- Migration `0010_integration_control_plane`: operator bindings, workspace connections, observations, audit.

## Sprint 09B security corrections

Targeted Foundry-loop fixes only (no runtime redesign):

| Issue | Fix |
|---|---|
| Turn deadline | Monotonic deadline covering create, tool execution and continuation; remaining timeout on `responses.create` |
| Context budget | Iterative shrink until serialized developer context ≤ 8 KiB |
| Toolset authorization | Execute only tools in the enabled set (`core` / `all`); deny others |
| Event order | Chronological persistence of authorization and execution events |
| Tool-result budget | Existing size limit applied to the full serialized function result |

## Architecture

Application-owned Integration Control Plane (`app/integrations/`):

- Operator bindings (`bindings.py`) — builtin synthetic/local plus environment-gated Azure bindings.
- Workspace connections — name, enabled, capabilities, authorized resources, agent access, revision, verification timestamps.
- Adapters — synthetic, local, Databricks SQL, Unity Catalog, ADLS Gen2, Data Factory.
- Live network gated by `CORTEX_LIVE_INTEGRATIONS` (default off). Semantic SQL additionally requires `CORTEX_DATABRICKS_ALLOW_COMPUTE`.
- Intelligence may execute published metrics against `storage_kind=connection_asset` when the connection is enabled; agent tools additionally require `agent_access`.
- Operations provider health includes connection overlays; ADF-shaped runs stay on the connection operations endpoint so existing `list_runs` contracts are unchanged.

## Connection lifecycle

`unverified` → verify observation → `operational` / `degraded` / `unavailable`. Disable sets `disabled` and blocks new adapter calls; audit and prior observations remain. Saving configuration never marks a connection operational.

## Authorization

Deny by default. Workspace membership, enabled flag, capability list and authorized resource prefixes are enforced server-side. Cross-workspace IDs return 404. Manually constructed out-of-scope asset ids return 403. No secrets, URLs or connection strings in registry rows.

## Capability matrix

| Provider | verify | discover | inspect | semantic_query | preview | operations_observe | Live default |
|---|---|---|---|---|---|---|---|
| synthetic catalog | yes | yes | yes | yes | yes | labelled fixture | n/a |
| synthetic unavailable | fails | blocked | — | — | — | — | n/a |
| local files | yes | yes | — | — | — | — | n/a |
| Databricks SQL | warehouse metadata | — | — | parameterized SQL | — | — | off |
| Unity Catalog | yes | catalogs/schemas/tables | columns | — | — | — | off |
| ADLS Gen2 | yes | prefixes | metadata | — | bounded | — | off |
| Data Factory | yes | — | — | — | — | run observations | off |
| Foundry | existing 09B contracts | — | — | — | — | — | gated tools |

MongoDB, Cosmos DB and generic Postgres are documented as future only and are not shown as operational.

## UX

- Connections module (`/w/{slug}/data/connections`): compact table, search/filters, guided add-from-binding, detail tabs (overview, assets, activity), verify/disable, synthetic labels.
- Data Hub: PageHeader, Connections shortcut, denser catalog table, provenance visible.
- Shell: slightly tighter sidebar and grouping; Settings link to connections.
- No vendor-logo card grid. Config save is not presented as connectivity success.

## Tests (local)

| Check | Result |
|---|---|
| `python -m pytest -q` | 98 passed |
| Playwright | 31 passed |
| lint, typecheck, production build | passed |

Screenshots: `evidence/sprint-09c/ui-connections-lifecycle.png`, `evidence/sprint-09c/ui-discovery-data-hub.png`.

CI must not set `CORTEX_LIVE_INTEGRATIONS`. No paid Azure calls in this environment.

## Operator handoff

See `docs/integrations/AZURE_DATA_HANDOFF.md`. Foundry remaining work is unchanged except Databricks serving is now adapter-ready, not live-verified.

## Known limitations

- Live Databricks / ADLS / ADF / Unity Catalog reads were not exercised.
- No warehouse auto-start, pipeline orchestration, or write tools.
- Semantic SQL is identifier-validated and parameterized; it is not a general SQL compiler.
- Full OS visual redesign remains Sprint 11B.
- Sprint 10 (actions, approvals) was not started.

## Sprint 10 readiness

Read-only tools can resolve authorized connection-backed metrics. Write actions, dry-run, Approval Center and deny-by-default mutation policy are still out of scope.
