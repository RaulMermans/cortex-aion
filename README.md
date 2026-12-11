# CORTEX AION

**The data foundation for agentic intelligence.**

An Azure-native data engineering project that turns operational records into validated, typed and traceable datasets for downstream analytics and future AI systems. Two independent business domains demonstrate ingestion, quality controls and lakehouse analytics.

> **Status — v0.3 Enterprise Lakehouse:** the RetailSur historical pipeline was executed in Azure Databricks on 11 December 2026. The public source-only adaptation has not yet been rerun. Kafka and Airflow are design proposals; agent-facing services are not implemented.

## Enterprise Lakehouse — RetailSur (v0.3)

A second business domain demonstrates an Azure Databricks / Delta Lake pipeline for historical retail sales, customer integration and business indicators. The original academic dataset is not redistributed.

```mermaid
flowchart LR
  A["Retail CSV / JSON"] --> B["Bronze"]
  B --> C["Silver + quality checks"]
  C --> Q["Quarantine"]
  C --> G["Gold — business KPIs"]
  B --> V["Store/day completeness"]
  V --> G
  G --> R["Reconciliation and reporting status"]
```

| Observed metric | Result |
|---|---:|
| Original lines | 105,275 |
| Duplicate lines removed | 1,500 |
| Valid Silver lines | 103,093 |
| Quarantine | 682 |
| Delta tables | 13 |
| Content comparison against persisted tables | 13/13 PASS |
| Core quality checks | 5/5 PASS |
| Source coverage on 31 October | 30/40 stores (75%) |

The final-day coverage issue is propagated as an explicit limitation of the business indicators. The snapshot is synthetic academic data, not a production workload. The observed comparison is with prior persisted contents, not two separately retained run logs.

- [RetailSur module and reproduction guide](azure/databricks/retailsur/README.md)
- [Databricks notebook — sanitized source](azure/databricks/retailsur/notebooks/retailsur_pipeline.ipynb)
- [Streaming and orchestration architecture — design only](azure/databricks/retailsur/architecture.md)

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

**Try the synthetic demo** (Python 3.11/3.12):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
python -m pytest -q
CORTEX_MODE=demo python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. For the real Azure connection, see the [application setup and acceptance checks](docs/v0.2-application.md).

**Status:** v0.2 application code added; live authenticated Azure smoke test pending. Demo uses synthetic records, clearly labeled. No AI model, hosted deployment or customer adoption is claimed.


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

## Implemented capabilities

- HTTP extraction using a bounded, ordered Socrata query.
- Azure Data Factory Copy Activity and Spark-backed Mapping Data Flow.
- ADLS Gen2 storage with hierarchical namespace; private containers and managed-identity authentication for ADF.
- Explicit nine-column input projection; conversion of New York local timestamps to UTC.
- Five ordered quality checks and a default quarantine branch, preserving rejected records.
- Parquet with Snappy compression, GitHub-backed ADF definitions, and independent reconciliation of downloaded files.

## Repository

| Component | Location |
|---|---|
| Ingestion pipeline | [pl_nyc311_ingestion](azure/adf/pipeline/pl_nyc311_ingestion.json) |
| Transformation pipeline | [pl_nyc311_transformation](azure/adf/pipeline/pl_nyc311_transformation.json) |
| Mapping Data Flow | [df_nyc311_quality](azure/adf/dataflow/df_nyc311_quality.json) |
| Source and storage datasets | [azure/adf/dataset](azure/adf/dataset/) |
| Linked services | [azure/adf/linkedService](azure/adf/linkedService/) |
| Validation evidence and reproduction guide | [docs/v0.1-validation.md](docs/v0.1-validation.md) |
| Portable local validation script | [scripts/validate_outputs.py](scripts/validate_outputs.py) |

## Reproduce the milestone

1. Provision ADF V2 and an ADLS Gen2 account in a region allowed by your Azure subscription. Enable hierarchical namespace and create private bronze, silver and quarantine containers.
2. Configure the linked services for your storage account and the public NYC Open Data endpoint. Grant the factory managed identity appropriate blob data access. Use separate read-only data access for inspection.
3. Import the ADF definitions under `azure/adf/` using the collaboration branch, adapt environment-specific endpoints, validate and publish.
4. Trigger ingestion, verify the Bronze CSV, then trigger transformation once. Keep the data-flow debug cluster off when not needed.
5. Download Bronze and all Parquet output parts into separate local folders. Follow the [validation guide](docs/v0.1-validation.md).

Source: [NYC 311 Service Requests](https://data.cityofnewyork.us/resource/erm2-nwe9.json). The query filters January 2024, sorts by creation time and identifier, and limits the extract to 5,000 rows. The observed extract covers only part of 1 January 2024, not a representative month. The live source may change historical records, so exact reproduction requires the original snapshot.

## Engineering boundaries

This is a working academic cloud prototype, not a production data platform. The NYC 311 ADF pipeline still lacks duplicate prevention and run-isolated output paths; repeated transformation runs may create additional files. RetailSur validates historical-snapshot idempotency, not incremental ingestion or production recovery. Strict schema enforcement, automated orchestration and a deployed streaming system are not implemented. No claim is made that every flagged record is an actual source-system error, or that unflagged data is universally correct.

## Roadmap

| Milestone | Scope | Status |
|---|---|---|
| v0.1 · Data Foundations | Ingestion, typed transformation, quality routing, reconciliation | Implemented and audited |
| v0.2 · Closure Integrity Review | Azure-backed review application, evidence export, tests | Code implemented; live acceptance pending |
| v0.3 · Enterprise Lakehouse | RetailSur, Spark SQL, PySpark, Delta, quality checks and snapshot idempotency | Historical Azure execution validated; public adaptation pending rerun |
| v0.4 · Trusted Context | Document storage, provenance-aware retrieval, access control and agent-facing interfaces | Planned |
| v1.0 · Agentic Data Infrastructure | Evaluated integration with real agent workflows | Exploratory |

## Academic context

Developed for the UAX Master's in Big Data for Business. This milestone implements two Unit 2 practical exercises: **Copy Activity in a pipeline** and **Code-free data transformation at scale**. Unit 3 adds the RetailSur layered Spark pipeline. The individual academic reports, original datasets and executed private notebooks are separate deliverables and are not published here.

No raw records, access keys or personal account identifiers are intentionally added by this documentation update. The repository is currently public; review existing Azure exports and Git history for environment identifiers before further promotion.

---
CORTEX AION · Enterprise Lakehouse · December 2026
