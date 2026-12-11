# RetailSur — Enterprise Lakehouse (v0.3)

A second, independent business domain for CORTEX AION. A historical retail dataset is processed in Azure Databricks with PySpark, Spark SQL and Delta Lake, complementing the existing NYC 311 data pipeline rather than replacing it.

## Architecture

```mermaid
flowchart TD
  A["Six CSV / JSON sources"] --> B["Bronze — 6 Delta tables"]
  B --> C["Silver — normalize, deduplicate, integrate CRM/ERP"]
  B --> V["Store/day completeness"]
  C --> Q["Quarantine — rejected lines"]
  C --> S["Silver — validated sales and customers"]
  V --> G["Gold — daily revenue, monthly margin, average basket"]
  S --> G
  G --> T["Quality checks and reconciliation"]
  T --> P["Provisional reporting / release decision"]
```

The existing FastAPI closure-review app serves the NYC 311 domain only. No RetailSur application, dashboard, agent interface, streaming broker or scheduled job has been deployed.

## Observed execution (11 December 2026)

| Evidence | Observed |
|---|---:|
| Original transaction lines | 105,275 |
| Exact duplicate lines removed | 1,500 |
| Valid Silver lines | 103,093 |
| Quarantined lines | 682 |
| CRM / ERP input rows | 1,560 / 1,500 |
| Consolidated customers | 1,500 |
| Gold daily revenue rows | 7,380 |
| Gold top-product rows | 10 |
| Gold average-basket rows | 33 |
| Persisted tables | 13 |
| Core quality assertions | 5/5 PASS |
| Content comparison against persisted tables | 13/13 PASS |
| Stores with source records on 31 October | 30/40 (75%) |

The reconciliation is 105,275 = 1,500 duplicates + 103,093 valid lines + 682 quarantined lines. The October 31 coverage gap is a source-data incident, not evidence that the ten stores made zero sales. Reported financial aggregates remain provisional. The five core checks cover uniqueness, mandatory fields, value ranges, customer referential integrity and financial reconciliation. The store/day control includes missing combinations rather than relying solely on grouped sales.

The optimized basket calculation uses a broadcast join for the small monthly coverage relation and removes a redundant global sort before persistence. Bidirectional multiset comparison verifies equivalent results; no performance speedup percentage is claimed. The notebook checks persisted table contents with `exceptAll` in both directions, excluding the ingestion timestamp. A matching table is left untouched; different contents fail rather than being silently overwritten. The exported evidence shows agreement with prior persisted contents, not two separately retained end-to-end execution logs.

## Reproduction

1. Use an Azure Databricks workspace and a runtime supporting the PySpark functions used in the notebook, Unity Catalog and Delta Lake. Create a dedicated catalog/schema and a volume for the input files.
2. Configure ADLS Gen2 containers named bronze, silver, quarantine and gold, their external locations and the necessary identities and permissions for external Delta tables. Do not use shared production tables.
3. Obtain the six authorized RetailSur October 2026 source files: ventas_2026_10.csv, productos.json, tiendas.csv, clientes_crm.csv, clientes_erp.csv and correspondencia_clientes.csv. The original academic dataset is deliberately not redistributed.
4. Import [the source-only notebook](notebooks/retailsur_pipeline.ipynb). Set the catalog, schema, storage_account and raw_path widgets to your own resources. Run all cells on the original input snapshot. The notebook contains snapshot-specific acceptance counts and dates; a different dataset requires an explicit adaptation.
5. Run again with identical inputs. Inspect each quality check, the store/day coverage warning and the 13-table comparison. Do not treat the presence of tables alone as proof of idempotence.

The public notebook was derived from the executed academic notebook. Saved outputs, workspace metadata, private resource names, an individual-customer exploration and an infrastructure inventory query have been removed. Environment configuration has been parameterized. This public adaptation has not yet been rerun in Azure. The private executed notebook is retained separately as evidence.

## Future work

- [Streaming and orchestration design](architecture.md): Kafka, Spark Structured Streaming and Airflow are proposed, not installed.
- Replace historical-snapshot assertions with configurable contracts and add an independently generated test dataset for public reproducibility.
- Implement run-isolated/incremental writes, automated scheduling and an explicit publication gate before production use.
- Add an operational review interface backed by Gold data; then evaluate an agent that can retrieve evidence through bounded, authorized tools.
