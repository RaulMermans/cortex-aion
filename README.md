<div align="center">

<img src="docs/brand/cortex-aion-lockup.png" alt="Cortex Aion" width="480" />

**From fragmented business data to evidence-backed decisions.**

An Azure-native business operating system prototype for data engineering, semantic analytics, data operations and business investigations.

![Azure](https://img.shields.io/badge/Azure-0078D4?logo=microsoftazure&logoColor=white) ![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white) ![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white) ![Delta Lake](https://img.shields.io/badge/Delta%20Lake-334155) ![Next.js](https://img.shields.io/badge/Next.js-000000?logo=nextdotjs) ![Status](https://img.shields.io/badge/status-active%20prototype-64748b)

[Lakehouse evidence](#enterprise-lakehouse--retailsur-v03) · [Document publishing](#track-a--document-intelligence-unit-4) · [Capability matrix](#what-is-implemented-vs-planned) · [Roadmap](ROADMAP.md)

</div>

---

## The problem

Operational data lives across transactional systems, CRM, ERP and analytical stores. Dashboards alone cannot explain whether a missing record is a business event or a data-quality failure. CORTEX AION explores how governed data pipelines, explicit semantic definitions and evidence-linked investigations can turn those fragmented records into reviewable decisions.

## Engineering at a glance

| Data engineering | Semantic & operational intelligence | Application engineering |
|---|---|---|
| Azure Databricks, ADLS Gen2, Unity Catalog, Spark SQL, Bronze/Silver/Gold Delta tables, quarantine and reconciliation | Entity definitions, relationship mappings, quality contracts, lineage, freshness, evidence snapshots and decision records | Next.js workspace, SQLite or PostgreSQL persistence, bounded local analytics, conversations and provider contracts |

| Documented historical execution | Result |
|---|---:|
| Source transaction lines | 105,275 |
| Valid Silver transaction lines | 103,093 |
| Persisted Delta tables | 13 |
| Core quality assertions | 5/5 PASS |
| Persisted content comparisons | 13/13 PASS |

These are developer-documented results of a fixed historical academic dataset, not throughput, customer adoption or production-scale benchmarks. The original source data is not distributed.

## Architecture and delivery status

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture/generated/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/architecture/generated/architecture-light.svg">
  <img src="docs/architecture/generated/architecture-light.svg" alt="Cortex Aion architecture: Azure data platform, Cortex Aion OS and Microsoft Foundry, with historical and gated integrations distinguished." width="1160">
</picture>

*Generated with [Archify](https://github.com/tt-a1i/archify). Dashed paths distinguish unavailable serving and gated agent integration. [Download the interactive HTML](https://raw.githubusercontent.com/RaulMermans/cortex-aion/main/docs/architecture/generated/architecture.html) and open it locally, or inspect the [editable architecture definition](docs/architecture/architecture.archify.json). See [architecture details](docs/ARCHITECTURE.md) for boundaries.*

**Status (14 December 2026, Sprint 09B):** historical RetailSur lakehouse execution is documented. Workspace investigations, evidence snapshots, data operations and the Aion application (conversations, context, read-only tools, Foundry Responses bridge) run locally. Native function-call transport is implemented and gated. RetailSur is not connected to live Azure data. Microsoft Foundry live tool acceptance is pending operator portal registration. Kafka and Airflow are not deployed.

RetailSur is the historical retail implementation and primary product workspace. NYC 311 is preserved as earlier academic work; Horizon Hospitality is a synthetic demonstration. Azure is the data execution track, Microsoft Foundry is the agent execution track, and this repository provides the application and integration layer.

[Agent instructions](AGENTS.md) · [Roadmap](ROADMAP.md) · [Capability evidence and boundaries](docs/MOCKED_VS_LIVE.md)

## Enterprise Lakehouse — RetailSur (v0.3)

A second business domain, independent of NYC 311, implements a historical retail lakehouse on Azure Databricks, ADLS Gen2, Unity Catalog and Delta Lake. It demonstrates PySpark and Spark SQL transformations, CRM/ERP customer integration, quarantine, financial aggregation and snapshot-level idempotency.

```mermaid
flowchart TD
    A["Six CSV / JSON sources"] --> B["Bronze — 6 Delta tables"]
    B --> S["Silver — validation, deduplication and enrichment"]
    S --> Q["Quarantine — rejected transaction lines"]
    S --> V["Validated sales and consolidated customers"]
    B --> C["Store/day completeness"]
    V --> G["Gold — 3 business indicators"]
    C --> G
    G --> R["Financial reconciliation and quality checks"]
    R -.-> F["Future serving APIs / agent tools"]
```

### Observed execution — October 2026 historical dataset

| Metric | Observed result |
|---|---:|
| Original transaction lines | 105,275 |
| Exact duplicate lines removed | 1,500 |
| Valid Silver transaction lines | 103,093 |
| Quarantined lines | 682 |
| Stores / products | 40 / 150 |
| Consolidated customers | 1,500 |
| Daily revenue / top products / average-ticket rows | 7,380 / 10 / 33 |
| Persisted Delta tables | 13 |
| Core quality assertions | 5/5 PASS |
| Content comparison against persisted tables | 13/13 PASS |
| Recorded net revenue | €8,553,493.66 |
| Recorded gross margin | €2,818,896.98 |
| Source coverage on 31 October | 30/40 stores (75%) |

The line-level reconciliation is **105,275 = 1,500 + 103,093 + 682**. The store/day coverage check identified ten stores without source records on 31 October. This does not establish zero sales or a confirmed stockout. Financial aggregates are provisional; completeness status is carried into Gold.

The notebook compares recalculated and persisted business content in both directions using Spark `exceptAll`, excluding the ingestion timestamp. It leaves matching tables unchanged and fails on changed content. This validates a fixed historical snapshot, not incremental updates. The saved academic execution shows 13/13 successful comparisons but does not retain two separate end-to-end run logs. A broadcast join and removal of redundant global ordering were studied for the average-ticket calculation; equivalent results were verified without claiming a measured speedup.

### Streaming and orchestration — architecture only

The notebook constructs a stable event identifier and uses batch Spark to simulate JSON messages and overlapping windows. It does not publish to Kafka or run a streaming query.

- Proposed Kafka topics: sales, store heartbeats and alerts; sales and alerts partition by store/product, heartbeats by store.
- Observed workload: 103,093 unique event identifiers; 5.42 events per active minute, peak 28 per minute. The median of 23,596 observed same-day, same-store, same-product consecutive sale-line intervals was 207.05 minutes (approximate p95: 619.48 minutes). Groups with fewer than two sale lines per day are excluded.
- Proposed streaming evaluation: five-second cadence, rotation-specific inactivation thresholds, a provisional 15-second event-time watermark, at-least-once delivery with deduplication and idempotent outputs. Periodic checks must also evaluate keys with no new sales. The under-one-minute target is measured after an anomaly condition becomes true, not necessarily after a physical stockout.
- Proposed Airflow DAG: daily 06:00 Europe/Madrid; Bronze, parallel Silver tasks, integration, quality checks, parallel Gold indicators, reconciliation and publication. Three retries for transient errors, five-minute delay, one active run; critical quality failures block publication.

Kafka, Spark Structured Streaming and Airflow are **not implemented as running services**. All experiments use historical or simulated static data.

### Notebook and reproducibility

[RetailSur Databricks notebook](azure/databricks/retailsur/retailsur_pipeline.ipynb) — published directly from Databricks Git folders in [commit 8db9a8f](https://github.com/RaulMermans/cortex-aion/commit/8db9a8fecf8830d172833c94c235285899746675).

Static review against the executed academic notebook confirms 90 public cells (87 unchanged source cells, three configuration edits, two exploratory cells removed), no saved cell outputs and no matches for the reviewed environment identifiers or common credential patterns. The original academic dataset and executed notebook are not distributed.

To reproduce with authorized data:

1. Configure Azure Databricks with Unity Catalog, a dedicated catalog and schema, and an input volume. Provision ADLS Gen2 containers named bronze, silver, quarantine and gold, with appropriate external locations and permissions. Use a dedicated test environment.
2. Supply the original six files: `ventas_2026_10.csv`, `productos.json`, `tiendas.csv`, `clientes_crm.csv`, `clientes_erp.csv`, `correspondencia_clientes.csv`.
3. Configure the notebook parameters `catalog`, `schema`, `storage_account` and `raw_path` through Databricks. On a fresh interactive notebook, initialize the four widgets before running the data-reading statements; blank defaults are not executable configuration. Do not commit environment-specific parameter values.
4. Execute the notebook and review the quality gate. Repeat against identical inputs to verify the persisted contents. The code includes snapshot-specific file names, dates and acceptance counts; new data requires adaptation.

**Runtime boundary:** the public parameterized copy has not been rerun in Azure after publication. The existing executed academic notebook is the source of the observed results above. The current FastAPI application serves NYC 311 only; RetailSur is not connected to it yet.

## Track A — Document Intelligence (Unit 4)

The RetailSur lakehouse now publishes structured data-quality incidents into Azure DocumentDB (MongoDB-compatible) through a second Databricks notebook. This is a working cloud integration, separate from the local product sprints and from the planned Foundry agent runtime.

```mermaid
flowchart LR
    B["Bronze sales and stores"] --> P["PySpark evidence construction"]
    S["Silver daily completeness"] --> P
    P --> D["DocumentDB incident collection"]
    D -.-> A["Future application / agent tools"]
```

[Document publishing notebook](azure/databricks/retailsur/02_document_publishing.ipynb) — published directly from Databricks Git folders. Reads the Bronze store and sales tables and Silver daily completeness, identifies missing store IDs with a left anti join, and converts incomplete dates into structured incident documents. The document contains evidence, business impact, source table references and an operational status.

| Observed validation (December 2026) | Result |
|---|---|
| Historical incident: 31 October 2026 | 30/40 stores reporting (75%); 10 absent |
| Databricks to DocumentDB authenticated connection | PASS |
| Existing incident update and repeated publication | PASS; second run reported zero modifications |
| Persisted content and unique incident ID | PASS |
| New-document upsert in isolated test collection | PASS |
| Repeated upsert preserves simulated resolved status | PASS |

A deterministic incident ID and MongoDB-compatible upserts prevent duplicate records for the tested snapshot. `$setOnInsert` preserves an existing operational status; the test uses a simulated status change, not a live agent. Missing sales records do not establish the underlying cause or a confirmed stockout.

### Reproduce

1. Reproduce the RetailSur Delta tables in an authorized Unity Catalog environment.
2. Provision Azure DocumentDB with MongoDB compatibility, and configure permitted network access for Databricks.
3. Create a Databricks secret scope and key holding the connection URI. Configure the notebook widgets for catalog, schema, secret scope, secret key and target database. Replace development defaults as appropriate; never commit the URI or credentials.
4. Ensure PyMongo is available in the notebook environment, then execute the notebook in order. Review the content checks and the isolated creation/idempotency test.

**Runtime boundary:** tested through interactive notebook executions; no scheduled or event-triggered job, permanent restricted serverless network route, live application connection, or agent integration is claimed. The notebook uses driver-side document collection for the small historical incident set; large-scale publishing needs a different batching strategy. The committed copy contains no saved cell outputs; validation is based on observed Databricks runs.

## What is implemented vs planned

| Capability | State |
|---|---|
| NYC 311 closure investigation (legacy) | Implemented — synthetic fixture on `/investigations/nyc311` |
| NYC 311 Azure blob read | Implemented — explicit `CORTEX_MODE=azure`; live smoke pending |
| OS shell (Next.js) | Implemented — workspace-scoped navigation |
| Workspace engine | Implemented — SQLite (local) or PostgreSQL persistence, create/archive/restore |
| Data Hub | Implemented — local catalog, CSV/JSON/Parquet onboarding, profiles, contracts |
| Ontology | Implemented — entity types, mappings, relationships, metric definitions, graph |
| Horizon ontology | Implemented — validated synthetic configuration |
| RetailSur ontology | Draft — documented columns only; Azure not connected |
| Intelligence / semantic analytics | Implemented — bounded local execution of published metrics |
| Horizon BI | Implemented — synthetic fixture calculations with provenance |
| RetailSur BI | Unavailable — definitions and descriptors only; no live KPIs |
| Entity Explorer | Implemented — published objects, relationships, segments, object search |
| Horizon CRM-style exploration | Implemented — generic components over Guest, Property, Booking, Service, Service transaction |
| RetailSur entity browsing | Unavailable — published definitions; datasets registered, not connected |
| Data Operations Center | Implemented — pipelines, quality, lineage, freshness, alerts (local/historical/synthetic) |
| Live Azure pipeline monitoring | Run history can be read through an authorized connection; live acceptance pending |
| RetailSur Data Hub descriptors | Registered, not connected — original files are not stored |
| Health, status, capabilities APIs | Implemented |
| DataProvider / AgentProvider contracts | Implemented (Foundry: unavailable) |
| RetailSur lakehouse | Historical — Databricks notebook + documented aggregates |
| RetailSur serving in the app | Not connected |
| RetailSur DocumentDB incident publishing | Implemented and tested in Azure — interactive notebook; app not connected |
| Business Investigations & Decision Center | Implemented — workspace cases, evidence, hypotheses, findings, decisions |
| RetailSur coverage investigation | Seeded demonstration from documented historical evidence |
| Horizon quality investigation | Seeded from actual local contract evaluation of synthetic data |
| Aion Agent application foundation | Implemented — conversations, context, read-only tools; Foundry not connected |
| Aion Agent live execution | Unavailable — Microsoft Foundry (Sprint 09B) |

## Application — Closure Integrity Review (v0.2 MVP)

CORTEX AION now includes a custom operations review application on top of the existing Azure data platform. It converts quality exceptions into agency-specific investigations, shows affected records and denominators, explains what must be reviewed, and exports an evidence report with source fingerprints.

**Cloud-native boundary:** Data Factory, Spark and ADLS remain responsible for data preparation and storage. The application adds domain-specific logic and UX, not a second data platform. Reads are deliberately bounded to the current historical batch. Large-scale aggregation belongs in Azure.

```mermaid
flowchart LR
    A["NYC 311 API"] --> B["ADF + Spark"]
    B --> C["ADLS Silver & Quarantine"]
    C -->|Entra ID / Azure SDK| D["FastAPI review service"]
    D --> E["Operations workspace"]
    D --> F["Evidence JSON"]
```

**Local OS (Sprint 02, no Azure credentials):**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
cd apps/web && npm ci && cd ../..
python -m pytest -q
./scripts/dev.sh
```

Open http://127.0.0.1:3000 (OS) and http://127.0.0.1:8000/legacy (v0.2 HTML). Commands: [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md). Azure mode: [`docs/v0.2-application.md`](docs/v0.2-application.md).

**Status:** v0.2 investigation preserved; live authenticated Azure smoke test still pending. Demo uses synthetic records, clearly labeled. No AI model, hosted deployment or customer adoption is claimed.


## Execution evidence (v0.1)

| Metric | Observed result |
|---|---:|
| Source records ingested | 5,000 |
| Silver records | 4,987 (99.74%) |
| Quarantine records | 13 (0.26%) |
| Missing / extra / duplicate identifiers | 0 / 0 / 0 |
| Bronze CSV / combined Parquet | 638,995 / 202,003 bytes |
| Storage reduction | 68.39% |
| Transformation activity duration | 4m 11s |
| Spark cluster startup | 2m 33s |

The 13 quarantined requests were marked Closed without a closing timestamp. Results are specific to one historical sample and one successful cloud execution; they are not a production-scale benchmark.

## NYC 311 architecture (v0.1)

```mermaid
flowchart TD
    API["NYC 311 · Socrata HTTP API"] --> COPY["ADF Copy Activity"]
    COPY --> B["ADLS Gen2 · Bronze CSV"]
    B --> N["Mapping Data Flow · normalizeDates"]
    N --> Q["evaluateQuality"]
    Q --> R{"routeByQuality"}
    R -->|VALID| S["Silver · Snappy Parquet"]
    R -->|Otherwise| X["Quarantine · Snappy Parquet"]
    B -.-> A["Independent Python audit"]
    S -.-> A
    X -.-> A
```

Two separately triggered pipelines decouple extraction from transformation. Bronze retains the nine selected source fields; the data flow adds three typed timestamps and one quality classification. Both output branches retain all 13 fields.

## NYC 311 implemented capabilities

- HTTP extraction using a bounded, ordered Socrata query.
- Azure Data Factory Copy Activity and Spark-backed Mapping Data Flow.
- ADLS Gen2 storage with hierarchical namespace; private containers and managed-identity authentication for ADF.
- Explicit nine-column input projection; conversion of New York local timestamps to UTC.
- Five ordered quality checks and a default quarantine branch, preserving rejected records.
- Parquet with Snappy compression, GitHub-backed ADF definitions, and independent reconciliation of downloaded files.

## Repository

| Component | Location |
|---|---|
| OS frontend | [apps/web](apps/web/) |
| FastAPI application | [app](app/) |
| Provider contracts | [app/providers](app/providers/) |
| RetailSur lakehouse notebook | [retailsur_pipeline.ipynb](azure/databricks/retailsur/retailsur_pipeline.ipynb) |
| RetailSur document publishing | [02_document_publishing.ipynb](azure/databricks/retailsur/02_document_publishing.ipynb) |
| Ingestion pipeline | [pl_nyc311_ingestion](azure/adf/pipeline/pl_nyc311_ingestion.json) |
| Transformation pipeline | [pl_nyc311_transformation](azure/adf/pipeline/pl_nyc311_transformation.json) |
| Mapping Data Flow | [df_nyc311_quality](azure/adf/dataflow/df_nyc311_quality.json) |
| Source and storage datasets | [azure/adf/dataset](azure/adf/dataset/) |
| Linked services | [azure/adf/linkedService](azure/adf/linkedService/) |
| Product / architecture docs | [docs](docs/) |
| Validation evidence and reproduction guide | [docs/v0.1-validation.md](docs/v0.1-validation.md) |
| Portable local validation script | [scripts/validate_outputs.py](scripts/validate_outputs.py) |

## Reproduce NYC 311 (v0.1)

1. Provision ADF V2 and an ADLS Gen2 account in a region allowed by your Azure subscription. Enable hierarchical namespace and create private bronze, silver and quarantine containers.
2. Configure the linked services for your storage account and the public NYC Open Data endpoint. Grant the factory managed identity appropriate blob data access. Use separate read-only data access for inspection.
3. Import the ADF definitions under `azure/adf/` using the collaboration branch, adapt environment-specific endpoints, validate and publish.
4. Trigger ingestion, verify the Bronze CSV, then trigger transformation once. Keep the data-flow debug cluster off when not needed.
5. Download Bronze and all Parquet output parts into separate local folders. Follow the [validation guide](docs/v0.1-validation.md).

Source: [NYC 311 Service Requests](https://data.cityofnewyork.us/resource/erm2-nwe9.json). The query filters January 2024, sorts by creation time and identifier, and limits the extract to 5,000 rows. The observed extract covers only part of 1 January 2024, not a representative month. The live source may change historical records, so exact reproduction requires the original snapshot.

## Optional Foundry runtime handshake (Sprint 09B)

The repository includes an opt-in SDK bridge to an existing named Foundry prompt agent. Default operation remains offline. See [configuration and acceptance](docs/integrations/FOUNDRY_AGENT_HANDOFF.md). Live application invocation is not yet verified; business context, tool registration, and cloud hosting remain pending.

## Engineering boundaries

This is a working academic cloud prototype, not a production data platform. NYC 311 ADF still lacks duplicate prevention and run-isolated output paths; repeated transformations may create additional files. RetailSur implements historical-snapshot deduplication and content comparison, not incremental ingestion or production recovery. Automated orchestration, real-time streaming, production monitoring, a RetailSur serving API and agent integration remain unimplemented. Quality rules are bounded to the observed cases; a flagged record is not proof of a source-system error. The Git repository versions code, not the Azure data itself.

## Roadmap

Canonical product-engineering map: [`ROADMAP.md`](ROADMAP.md). Twelve local sprints; **v1.0 cloud integration is outside those sprints**.

| Milestone | Scope | Status |
|---|---|---|
| v0.1 · Data Foundations | Ingestion, typed transformation, quality routing, reconciliation | Implemented and audited |
| v0.2 · Closure Integrity Review | Azure-backed review application, evidence export, tests | Code implemented; live acceptance pending |
| v0.3 · Enterprise Lakehouse | RetailSur, Spark, Delta Lake, quality checks, snapshot idempotency | Historical run validated; source versioned; parameterized rerun pending |
| v0.4 · Platform foundation | OS shell, platform API, providers, CI | Sprint 01 |
| v0.5 · Business data core (start) | Persistent workspaces | Sprint 02 (this tree) |
| Track A — Document Intelligence | NoSQL incident publishing from Delta Lake | Interactive cloud validation completed; automated orchestration and serving pending |
| Track A next | Incremental platform, serving APIs | Planned outside product sprints |
| v1.0 · Azure + Foundry integration | Evaluated live cloud handshake | Outside local sprints |

## Academic context

Developed for the UAX Master's in Big Data for Business. This milestone implements two Unit 2 practical exercises: **Copy Activity in a pipeline** and **Code-free data transformation at scale**. Unit 3 implements the RetailSur historical lakehouse and documents conceptual Kafka and Airflow designs. Unit 4 extends Track A with a cloud document-publishing prototype; the separate local MongoDB academic exercise is not part of this repository. The individual academic reports, original datasets and private execution outputs are separate deliverables.

No raw records, access keys or personal account identifiers are intentionally added by this documentation update. The repository is currently public; review existing Azure exports and Git history for environment identifiers before further promotion.

---
CORTEX AION · Enterprise Lakehouse · December 2026
