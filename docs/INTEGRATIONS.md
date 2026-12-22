# Integrations

## Azure Data Platform (Track A)

| Asset | Location | App coupling |
|---|---|---|
| NYC 311 ADF | `azure/adf/` | None at runtime. Azure mode reads two explicit Parquet blobs. |
| RetailSur notebook | `azure/databricks/retailsur/retailsur_pipeline.ipynb` | Data Hub registers source/table descriptors only. Not connected. |

Live reads use Entra ID (`AzureCliCredential` or `ManagedIdentityCredential`) and exact blob paths. No access keys. Bounded: 8 MiB/blob, 10k rows.

Sprint 03 registers safe Azure Data Lake and Databricks *descriptors*. It does not open connections, issue signed URLs, or run SQL against Databricks.

Sprint 07 exposes a typed `OperationsTelemetryProvider` (`list_pipelines`, `list_runs`, topology, lineage, quality, health). The Azure Monitor adapter remains an unconnected stub.

Sprint 09C adds the Integration Control Plane (`app/integrations/`). Workspace connections reference operator bindings. Databricks SQL, Unity Catalog, ADLS Gen2 and Data Factory adapters are implemented and **disabled until** `CORTEX_LIVE_INTEGRATIONS=1`. Verification does not start SQL warehouses. Synthetic catalog fixtures are labelled and used for offline tests. See `docs/integrations/AZURE_DATA_HANDOFF.md` and ADR-015.

Sprint 12B connects those adapters and the live Gold reader to the ontology, metrics, operations, agent tools and investigations. See `docs/architecture/ENTERPRISE_INTEGRATION.md`.

Sprint 11A adds the Integration Hub view (`GET /api/v1/workspaces/{id}/integrations/hub`) over those same bindings and connections. Future providers must follow `docs/integrations/PROVIDER_EXTENSION.md`. No plugin runtime is included.

## Microsoft Foundry (Track B)

Production agent is authored in Foundry. `UnavailableFoundryProvider` remains the default. An opt-in Azure AI Projects 2.x bridge can invoke the named prompt agent. Native function-call continuation is gated (`CORTEX_FOUNDRY_TOOLS_ENABLED`). See `docs/integrations/FOUNDRY_AGENT_HANDOFF.md`.

Contract fields reserved: conversation id, workspace context, user message, agent response, evidence refs, tool events, errors.

Sprint 04 exposes `GET /api/v1/workspaces/{id}/ontology/context`: typed entity, relationship and metric metadata from a **published revision snapshot**. Names and descriptions are untrusted author text. Raw records are not included.

Sprint 05 adds the same-authoritative metric API (`/intelligence/metrics`, `/query`, `/drilldown`, `/overview`) for future Foundry tools (`list_business_metrics`, `query_metric`, …). No Foundry HTTP client is added.

Sprint 06 adds `GET .../entities/{id}/records/{identity}/context`: workspace, published revision, entity, record identity, relationship and metric references, provenance pointers and limitations. Raw source properties are omitted from the default context. The agent remains `not_configured`.

Sprint 07 adds `GET .../operations/context`: pipelines, recent observations, quality results, freshness limitations, provider availability, lineage references and alerts. Descriptions are untrusted. No LLM is invoked.

Sprint 08 adds `GET .../investigations/{id}/context`: investigation identity, bounded evidence references, hypothesis/finding/decision ids, limitations and available future tools (`get_investigation_context`, `list_investigation_evidence`, `propose_hypothesis`, …). User-authored text is untrusted. Tools are not configured in Foundry.

## Local demo

`CORTEX_MODE=demo` uses synthetic NYC 311-shaped rows in `app/source.py:demo_batch`. Not municipal data.
