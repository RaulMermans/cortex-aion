# Integrations

## Azure Data Platform (Track A)

| Asset | Location | App coupling |
|---|---|---|
| NYC 311 ADF | `azure/adf/` | None at runtime. Azure mode reads two explicit Parquet blobs. |
| RetailSur notebook | `azure/databricks/retailsur/retailsur_pipeline.ipynb` | Data Hub registers source/table descriptors only. Not connected. |

Live reads use Entra ID (`AzureCliCredential` or `ManagedIdentityCredential`) and exact blob paths. No access keys. Bounded: 8 MiB/blob, 10k rows.

Sprint 03 registers safe Azure Data Lake and Databricks *descriptors*. It does not open connections, issue signed URLs, or run SQL against Databricks.

Sprint 07 exposes a typed `OperationsTelemetryProvider` (`list_pipelines`, `list_runs`, topology, lineage, quality, health). The Azure Monitor adapter is an unconnected stub. Future: Databricks SQL warehouse, Gold serving, live ADF/Jobs APIs.

## Microsoft Foundry (Track B)

Production agent is authored in Foundry. `UnavailableFoundryProvider` remains the default (`available: false`, `reason: not_configured`). Sprint 09A adds application conversations, context assembly and authorized read-only tool dispatch. No Foundry SDK is installed. See `docs/integrations/FOUNDRY_AGENT_HANDOFF.md`.

Contract fields reserved: conversation id, workspace context, user message, agent response, evidence refs, tool events, errors.

Sprint 04 exposes `GET /api/v1/workspaces/{id}/ontology/context`: typed entity, relationship and metric metadata from a **published revision snapshot**. Names and descriptions are untrusted author text. Raw records are not included.

Sprint 05 adds the same-authoritative metric API (`/intelligence/metrics`, `/query`, `/drilldown`, `/overview`) for future Foundry tools (`list_business_metrics`, `query_metric`, …). No Foundry HTTP client is added.

Sprint 06 adds `GET .../entities/{id}/records/{identity}/context`: workspace, published revision, entity, record identity, relationship and metric references, provenance pointers and limitations. Raw source properties are omitted from the default context. The agent remains `not_configured`.

Sprint 07 adds `GET .../operations/context`: pipelines, recent observations, quality results, freshness limitations, provider availability, lineage references and alerts. Descriptions are untrusted. No LLM is invoked.

Sprint 08 adds `GET .../investigations/{id}/context`: investigation identity, bounded evidence references, hypothesis/finding/decision ids, limitations and available future tools (`get_investigation_context`, `list_investigation_evidence`, `propose_hypothesis`, …). User-authored text is untrusted. Tools are not configured in Foundry.

## Local demo

`CORTEX_MODE=demo` uses synthetic NYC 311-shaped rows in `app/source.py:demo_batch`. Not municipal data.
