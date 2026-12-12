# Sprint 04 — Business Ontology Engine

## Objective

Dataset-agnostic entity types, property mappings, relationships and semantic metric definitions at the application layer.

## Scope

Workspace-scoped ontology persistence, validation, revision snapshots, a visual editor/graph, Horizon demonstration ontology, and a grounded RetailSur draft. NYC 311 is legacy-only and is not an ontology mapping target.

## Dependencies

Sprints 02–03.

## Tasks

Entity registry; dataset-version-aware mappings; relationship and metric definitions; validation; revisions; semantic context contract; Horizon seed; RetailSur draft.

## Deliverables

Ontology module, contracts, lean tests, ADR-009.

## Acceptance

Operators can define an object type and mappings without changing core architecture. UI does not claim Azure Unity Catalog sync unless connected. Unavailable data is never shown as validated.

## Exclusions

Full Foundry ontology clone, write-back to Unity Catalog, metric execution, dashboards, agent chat.
