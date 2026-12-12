# Sprint 07 — Data Operations Center

## Objective

Give workspace operators visibility into documented, locally observed and explicitly synthetic operational evidence: pipelines, runs, lineage, quality, freshness, alerts and provider health. Azure executes; Cortex Aion observes.

## Scope

Track C only. Pipelines and Data Quality modules; lineage; freshness policies; derived alerts; typed future Azure telemetry contracts. NYC 311 is excluded from the operational product demonstration.

## Dependencies

Sprints 03–06. RetailSur lakehouse evidence in `README.md` and `azure/databricks/retailsur/retailsur_pipeline.ipynb` (read-only).

## Tasks

See the execution brief. Related-record corrections from Sprint 06 are in scope. Do not start Sprint 08.

## Deliverables

`app/operations/`, migration `0006_operations`, Pipelines and Quality UIs, ADR-012, completion report, `evidence/sprint-07/`.

## Acceptance

Operators can distinguish locally observed, historical documented, synthetic demonstration, verified live (unused) and unavailable evidence. Unknown run timestamps stay unknown. No Azure credentials required.

## Exclusions

ADF/Databricks execution, scheduling, retries, notifications, column-level lineage, graph databases, investigations, Foundry agents.
