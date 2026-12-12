"""RetailSur historical lakehouse figures, sourced from repository documentation.

Values are not live telemetry. They must not be hardcoded in frontend components.
"""
from __future__ import annotations

README_SOURCE = "README.md"
NOTEBOOK_SOURCE = "azure/databricks/retailsur/retailsur_pipeline.ipynb"
DOCUMENTED_VALIDATION_DATE = "2026-12-11"
HISTORICAL_PERIOD = "2026-10"

# Notebook expected counts (recuentos_esperados / recuentos_procesados) and README table.
ORIGINAL_TRANSACTION_LINES = 105_275
EXACT_DUPLICATE_LINES = 1_500
SILVER_TRANSACTION_LINES = 103_093
QUARANTINED_LINES = 682
CONSOLIDATED_CUSTOMERS = 1_500
CORE_QUALITY_ASSERTIONS_PASS = 5
CORE_QUALITY_ASSERTIONS_TOTAL = 5
CONTENT_COMPARISON_PASS = 13
CONTENT_COMPARISON_TOTAL = 13
STORES_WITH_SOURCE_31_OCT = 30
STORES_TOTAL = 40

RECONCILIATION_IDENTITY = (
    f"{ORIGINAL_TRANSACTION_LINES:,} = {EXACT_DUPLICATE_LINES:,} + "
    f"{SILVER_TRANSACTION_LINES:,} + {QUARANTINED_LINES:,}"
)

INTERPRETATION = (
    "Missing records for ten stores on 31 October do not prove zero sales or stockouts. "
    "Historical financial aggregates remain provisional because of completeness limitations. "
    "The 13/13 comparisons validate matching content for a fixed historical snapshot; they do not "
    "prove incremental processing or two independently recorded end-to-end execution runs. "
    "Stage execution times and performance improvements are not recorded. Azure is not connected."
)


def historical_observations() -> list[dict[str, object]]:
    shared_ref = f"{README_SOURCE}; {NOTEBOOK_SOURCE}"
    return [
        {
            "seed_key": "retailsur:obs:original-lines",
            "category": "reconciliation",
            "title": "Original transaction lines",
            "description": "Documented Bronze sales line count before deduplication.",
            "value": ORIGINAL_TRANSACTION_LINES,
            "unit": "rows",
        },
        {
            "seed_key": "retailsur:obs:duplicates",
            "category": "reconciliation",
            "title": "Exact duplicate lines removed",
            "description": "Documented exact-duplicate sales lines excluded from Silver.",
            "value": EXACT_DUPLICATE_LINES,
            "unit": "rows",
        },
        {
            "seed_key": "retailsur:obs:silver-lines",
            "category": "reconciliation",
            "title": "Valid Silver transaction lines",
            "description": "Documented Silver sales lines after quality routing.",
            "value": SILVER_TRANSACTION_LINES,
            "unit": "rows",
        },
        {
            "seed_key": "retailsur:obs:quarantine",
            "category": "quarantine",
            "title": "Quarantined lines",
            "description": "Documented quarantine_ventas count. Individual rejected rows are not accessible here.",
            "value": QUARANTINED_LINES,
            "unit": "rows",
        },
        {
            "seed_key": "retailsur:obs:customers",
            "category": "reconciliation",
            "title": "Consolidated customers",
            "description": "Documented Silver customer master count.",
            "value": CONSOLIDATED_CUSTOMERS,
            "unit": "rows",
        },
        {
            "seed_key": "retailsur:obs:quality-assertions",
            "category": "quality",
            "title": "Core quality assertions",
            "description": "Documented notebook quality assertions for the historical snapshot.",
            "value": CORE_QUALITY_ASSERTIONS_PASS,
            "denominator": CORE_QUALITY_ASSERTIONS_TOTAL,
            "unit": "assertions",
        },
        {
            "seed_key": "retailsur:obs:content-comparison",
            "category": "quality",
            "title": "Content comparison against persisted tables",
            "description": "Snapshot-level exceptAll comparisons. Not proof of incremental processing.",
            "value": CONTENT_COMPARISON_PASS,
            "denominator": CONTENT_COMPARISON_TOTAL,
            "unit": "tables",
        },
        {
            "seed_key": "retailsur:obs:coverage-31-oct",
            "category": "completeness",
            "title": "Source coverage on 31 October",
            "description": "Stores with source records on 31 October. Absence is not a stockout.",
            "value": STORES_WITH_SOURCE_31_OCT,
            "denominator": STORES_TOTAL,
            "unit": "stores",
        },
        {
            "seed_key": "retailsur:obs:identity",
            "category": "reconciliation",
            "title": "Transaction-line identity",
            "description": RECONCILIATION_IDENTITY,
            "value": ORIGINAL_TRANSACTION_LINES,
            "unit": "rows",
        },
    ]
