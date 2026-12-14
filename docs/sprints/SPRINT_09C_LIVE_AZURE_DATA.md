# Sprint 09C — Live Azure Data Integration

## Objective

Connect authorized, read-only Azure data providers without changing agent tool names.

## Scope

- Databricks SQL connector for published metric execution.
- ADLS Gen2 bounded reads for authorized dataset versions.
- Unity Catalog metadata discovery.
- Data Factory monitoring observations.
- Verified provider readiness (never inferred from configuration alone).

## Dependencies

Sprint 09B tool dispatch. Operator-side Azure permissions (Track A).

## Constraints

Reuse `query_metric`, `inspect_dataset` and operations tools. Do not add workspace-specific agent logic. Do not claim live connectivity without a verified read.

## Exclusions

Write tools, lakehouse redesign, unrestricted SQL, public deployment.
