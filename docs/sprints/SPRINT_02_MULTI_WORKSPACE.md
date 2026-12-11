# Sprint 02 — Multi-workspace Engine

## Objective

Persistent, isolated business workspaces with configuration, replacing the Sprint 01 read-only catalog.

## Scope

Workspace model, local application store, switcher write-path, isolation of capability context, migration of NYC 311 as a workspace instance.

## Dependencies

Sprint 01 shell, ADR-005, ADR-006.

## Tasks

Define workspace schema; choose local store; CRUD API; selector persistence; isolation tests; no cloud IAM.

## Deliverables

Workspace API + UI, tests, ADR if store choice needs one.

## Acceptance

Create/switch/list workspaces locally; NYC 311 investigation still works in its workspace; RetailSur remains unconnected.

## Exclusions

Multi-tenant SaaS auth, billing, remote control plane.
