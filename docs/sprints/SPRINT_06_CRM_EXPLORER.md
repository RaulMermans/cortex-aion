# Sprint 06 — CRM Intelligence & Universal Enterprise Entity Explorer

## Objective

Build a persistent, workspace-aware, read-first enterprise object explorer over published ontology revisions. A customer is one business object, not a hardcoded platform assumption.

## Scope

- Entity discovery, semantic record tables, stable record URLs.
- Direct and inverse one-hop relationship navigation.
- Contextual metrics reused from Intelligence (Sprint 05).
- Evidence-based activity timelines from mapped date properties.
- Saved entity segments and bounded workspace object search.
- Future Aion Agent entity-context contract (no Foundry runtime).
- Horizon demonstration; RetailSur honest unavailable/unconnected states.

NYC 311 remains legacy academic functionality and is **not** part of this explorer. There is no agency-as-entity demonstration.

## Dependencies

Sprints 04–05 (ontology, published revisions, Intelligence).

## Deliverables

`app/entities/` API, Entity Explorer UI at `/w/{slug}/customers`, Alembic `0005_entities`, ADR-011, tests and evidence.

## Acceptance

Operators can browse published entities, open records, follow declared relationships, inspect scoped metrics and save segments locally, without Azure credentials or CRM write-back.

## Exclusions

Azure connectors, CRM write-back, record create/edit/delete, email/marketing, multi-hop graphs, Elasticsearch, agent conversations, production authentication.
