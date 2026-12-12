# Sprint 03 — Data Hub & Universal Dataset Onboarding

## Objective

Build a persistent, workspace-scoped Data Hub so operators can register sources and datasets, onboard bounded local CSV/JSON/Parquet files, inspect schema and profiles, explore records, version datasets, define structural contracts, and register Azure references without claiming connectivity.

NYC 311 is **not** registered in the Data Hub. It remains legacy academic functionality.

## Scope

Typed DataSource, Dataset, DatasetVersion, DatasetColumn, DataProfile and DataContract models; Alembic migration from Sprint 02; local storage provider; generic catalog and dataset workspace in `apps/web`; RetailSur historical descriptors; Horizon Hospitality synthetic fixtures.

## Dependencies

Sprint 02 workspaces, identity, module registry, DataProvider resolver.

## Tasks

See the execution brief. Implementation sequence S03-T01–T12.

## Deliverables

Workspace-scoped APIs under `/api/v1/workspaces/{id}/sources|datasets`, Data Hub UI, tests, ADR-008, evidence.

## Acceptance

Operators can catalog and inspect datasets per workspace without Azure. External references stay disconnected. Local uploads persist. Horizon and RetailSur share the same components.

## Exclusions

Live Azure connectors, ontology engine, BI, CDC, Foundry, NYC 311 product integration, original RetailSur file distribution.
