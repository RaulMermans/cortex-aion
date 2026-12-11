# ADR-006: Application state versus enterprise data

- Status: Accepted
- Date: 2026-12-11

## Context

Mixing lakehouse tables with UI configuration creates a second source of truth.

## Decision

Enterprise facts stay in Azure (Delta/Parquet). The application may later persist workspaces, investigation notes, approvals and UI configuration in an application store. Sprint 01 persists nothing durable beyond process memory.

## Alternatives

- SQLite for everything including “metrics” — rejected.
- Write-back to Delta from the web app — rejected for this phase.

## Consequences

No PostgreSQL in compose. Future app DB is for OS state only.
