# Sprint 02 — Multi-workspace Engine

## Objective

Persistent, isolated business workspaces with configuration, replacing the Sprint 01 read-only catalog.

## Scope

Workspace model, SQLite application store, Alembic migrations, CRUD API, workspace-scoped routing, switcher write-path, creation and management UX, module registry, local identity isolation.

NYC 311 is **legacy academic functionality**, not a default workspace. RetailSur is the primary enterprise workspace. Horizon Hospitality is a synthetic second workspace.

## Dependencies

Sprint 01 shell, ADR-005, ADR-006, ADR-007.

## Tasks

See the Sprint 02 execution brief. Persistence, domain, API, registry, frontend context, workspace experience, Overview, verification.

## Deliverables

Workspace API + UI, tests, ADR-007, completion report.

## Acceptance

Create, switch, list, archive, restore and configure workspaces locally. Overview is workspace-aware. NYC 311 investigation remains on its legacy route. RetailSur remains unconnected to live Azure serving.

## Exclusions

Multi-tenant SaaS auth, billing, remote control plane, Foundry runtime, dataset onboarding.
