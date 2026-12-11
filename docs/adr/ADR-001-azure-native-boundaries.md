# ADR-001: Azure-native system boundaries

- Status: Accepted
- Date: 2026-12-11

## Context

Cortex Aion must not become a local Spark, orchestration or agent platform. Academic work already lives in ADF and Databricks.

## Decision

Three tracks: Azure Data Platform (execution of data), Microsoft Foundry (execution of agents), Cortex Aion (application and contracts). Product code consumes bounded APIs/files; it does not provision cloud resources or run alternative engines.

## Alternatives

- Rebuild ingestion in Python/Airflow in-repo — rejected (duplicates Track A).
- Local LLM / LangChain agent — rejected (duplicates Track B, paid APIs, wrong runtime).

## Consequences

Sprint 01 has no Azure calls in default mode. Cloud features are optional and explicit. Later sprints add providers, not engines.
