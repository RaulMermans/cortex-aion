# Integrations

## Azure Data Platform (Track A)

| Asset | Location | App coupling |
|---|---|---|
| NYC 311 ADF | `azure/adf/` | None at runtime. Azure mode reads two explicit Parquet blobs. |
| RetailSur notebook | `azure/databricks/retailsur/retailsur_pipeline.ipynb` | Data Hub registers source/table descriptors only. Not connected. |

Live reads use Entra ID (`AzureCliCredential` or `ManagedIdentityCredential`) and exact blob paths. No access keys. Bounded: 8 MiB/blob, 10k rows.

Sprint 03 registers safe Azure Data Lake and Databricks *descriptors*. It does not open connections, issue signed URLs, or run SQL against Databricks.

Future: Databricks SQL warehouse, Gold serving, pipeline status APIs.

## Microsoft Foundry (Track B)

Production agent is authored in Foundry. Sprint 01 exposes `AgentProvider` with `available: false`, `reason: not_configured`. No chat execution, no simulated replies.

Contract fields reserved: conversation id, workspace context, user message, agent response, evidence refs, tool events, errors.

## Local demo

`CORTEX_MODE=demo` uses synthetic NYC 311-shaped rows in `app/source.py:demo_batch`. Not municipal data.
