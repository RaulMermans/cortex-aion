# Sprint 12B — End-to-End Enterprise Integration

## Objective

Connect the existing sources, ontology, analytics, entities, operations, agent, investigations and governance into one flow. Depth, not new features.

## Scope

One access rule for connected sources, live Gold and Databricks through the published ontology, one analytical result, observed Data Factory runs, per-capability status, governed agent context, and evidence that keeps its source.

## Dependencies

Sprints 09C, 10, 11A and 12A. Merged baseline: `7a17b16`.

## Acceptance

- Supported Gold metrics run through the semantic engine and reach Intelligence, Overview, agent tools and investigations with the same value and source.
- Every result says whether it is live, historical, synthetic, uploaded, definition only, unavailable or blocked.
- An unavailable source gives no number, starts no compute and is never replaced by other data.
- Observed Azure runs stay apart from historical run evidence.
- Sprint 12A protections and existing screens keep working.

## Exclusions

Azure provisioning or changes, IAM, Foundry agent versions, compute starts, pipeline runs, public ingress, executive dashboards (12C), public demo (12D).

## Records

Flows and mappings: `docs/architecture/ENTERPRISE_INTEGRATION.md`. Live checks: `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`. Results: `SPRINT_12B_COMPLETION_REPORT.md`.

No ADR was added: the work applies ADR-010, ADR-012 and ADR-015 rather than changing them.
