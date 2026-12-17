# Azure data integration — operator handoff

Offline software for Sprint 09C is implemented. This is not live Azure acceptance.

## Layers

| Layer | Owner | What it is |
|---|---|---|
| Trusted binding | Operator / environment | Approved host, warehouse id, account, factory name. No secrets in Git. |
| Workspace connection | Workspace editor | Name, enabled, authorized resources, agent access, capabilities subset. |
| Azure IAM | Operator | Entra identity used by the API process. Cortex authorization does not replace it. |

## Bindings (appear only when env is set)

| Binding id | Provider | Capabilities | Env |
|---|---|---|---|
| `binding.databricks.sql` | Databricks SQL | verify, semantic_query | `CORTEX_DATABRICKS_HOST`, `CORTEX_DATABRICKS_HTTP_PATH`, `CORTEX_DATABRICKS_WAREHOUSE_ID`, `CORTEX_DATABRICKS_ALLOWED_CATALOGS` |
| `binding.databricks.unity` | Unity Catalog | verify, discover, inspect | same host + catalogs |
| `binding.adls.gen2` | ADLS Gen2 | verify, discover, inspect, preview | `CORTEX_ADLS_ACCOUNT`, `CORTEX_ADLS_ALLOWED_CONTAINERS` |
| `binding.adf.factory` | Data Factory | verify, operations_observe | `CORTEX_ADF_SUBSCRIPTION_ID`, `CORTEX_ADF_RESOURCE_GROUP`, `CORTEX_ADF_FACTORY_NAME` |

Host and resource names are names, not URLs or connection strings. Tokens stay in the process identity (CLI or managed identity).

## Gates

```
CORTEX_LIVE_INTEGRATIONS=1     # required for any live adapter call; default off
CORTEX_DATABRICKS_ALLOW_COMPUTE=1  # required for semantic SQL; verification does not start warehouses
```

Stopped SQL warehouses remain `compute_unavailable`. Cortex will not start them.

## Resource-ref format

- Databricks / Unity: `catalog.schema.table`
- ADLS: `container/path-prefix`
- ADF: factory-scoped pipeline run ids from the live API (not invented)

## Auth

Reuse existing Entra (`AzureCliCredential` / `ManagedIdentityCredential`). Do not store keys, SAS, PAT or connection strings in SQLite or the frontend.

## Verification procedure (operator)

1. Leave `CORTEX_LIVE_INTEGRATIONS` unset in local and CI.
2. Grant the API identity read roles on the approved warehouse, catalogs, containers and factory.
3. Set binding env vars (names only) and `CORTEX_LIVE_INTEGRATIONS=1` on the API process.
4. Create a workspace connection from the approved binding. Status stays **unverified**.
5. Run **Verify**. Status becomes operational only if the adapter observes a successful read.
6. Discover, inspect and register one authorized asset. Map ontology and publish metrics separately.
7. Optional: enable agent access, then exercise `query_metric` through Foundry (still gated by `CORTEX_FOUNDRY_TOOLS_ENABLED`).

## Status of this sprint

| Claim | State |
|---|---|
| Adapter implemented | yes (bounded, read-only) |
| Offline verified | yes (synthetic + local fixtures) |
| Infrastructure configured | operator |
| Live verified | **pending** |
| Full application accepted | **pending** live identity exercise |

## Limitations

- No write, retry, cancel, schedule or warehouse start.
- No arbitrary SQL from the browser or model.
- MongoDB, Cosmos DB and generic Postgres connectors are not implemented.
- Foundry remains the agent runtime (see `FOUNDRY_AGENT_HANDOFF.md`).

Rollback: unset `CORTEX_LIVE_INTEGRATIONS`. Disable the workspace connection. Existing audit rows remain.
