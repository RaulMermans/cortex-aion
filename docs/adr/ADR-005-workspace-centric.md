# ADR-005: Workspace-centric, dataset-agnostic design

- Status: Accepted
- Date: 2026-12-11

## Context

NYC 311 and RetailSur are implementations, not the product. Hardcoding retail finance into the shell would block other industries.

## Decision

Navigation and modules are workspace-shaped (Overview, Intelligence, Customers, …) with dataset-specific workflows behind routes and providers. Sprint 01 ships a read-only catalog. No RetailSur KPIs in dashboard widgets.

## Alternatives

- NYC-311-only IA — rejected (product limit).
- Full multi-tenant persistence now — deferred to Sprint 02.

## Consequences

Empty states are first-class. Domain packages must not assume a single schema beyond provider contracts.
