# Sprint 07 completion report

Status: **complete locally**. Remote GitHub Actions not yet inspected at the time of this report.

## 1. Executive summary

Sprint 07 adds a workspace-scoped Data Operations Center. Pipelines, runs, topology, lineage, quality aggregation, quarantine summaries, freshness policies, derived alerts and provider health share one provenance vocabulary. RetailSur presents documented lakehouse evidence without claiming a live Azure connection. Horizon presents actual local contract results plus one explicitly synthetic failed run.

## 2. Baseline

- Fetched `origin/main` at merge `c1b9759` (PR #8, Sprint 06).
- Implementation head cited in the brief: `01c39a8`.
- Working tree was clean. Branch: `cursor/sprint-07-data-operations-fa21`.

## 3. Sprint 06 related-record corrections

- `query_related` returns `related_count`/`total` as `null` when the related dataset is unavailable and does not load it or invent an empty result.
- Requested navigation direction must match the published relationship and current entity. Archived relationships are rejected.
- Cardinality violations remain warnings (including inverse `one_to_many`); matches are not silently truncated.

## 4. Operational architecture

SQLite metadata (ADR-012): `PipelineDefinition`, `PipelineRun`, `OperationalObservation`, `FreshnessPolicy`, `OperationalAlertAck`. Profiles, contracts and ontology revisions are reused, not copied. `UnconnectedAzureMonitorProvider` is a stub with no network calls.

Provenance: `locally_observed` | `historical_documented` | `synthetic_demonstration` | `verified_live` (unused) | `unavailable`.

## 5. RetailSur historical evidence

Sourced from `README.md` and `azure/databricks/retailsur/retailsur_pipeline.ipynb` (notebook expected counts). Not hardcoded in frontend components.

| Observation | Value |
|---|---:|
| Original transaction lines | 105,275 |
| Exact duplicates removed | 1,500 |
| Silver transaction lines | 103,093 |
| Quarantined lines | 682 |
| Consolidated customers | 1,500 |
| Quality assertions | 5/5 |
| Content comparisons | 13/13 |
| Coverage 31 Oct | 30/40 stores |

Historical run status `succeeded` with **unknown** start, end and duration. Stage outcomes are `unknown`. Azure is not live.

## 6. Horizon local vs synthetic

- Local onboarding run: timestamps from seeded `dataset_versions` (`locally_observed`).
- Quality Issues structural contract is seeded and evaluated through the Data Hub engine.
- One synthetic demonstration workflow with a failed run (`synthetic_demonstration`), timestamps unknown.

## 7. Lineage, quality, freshness, alerts

Lineage edges distinguish physical processing, declared pipeline dependencies, semantic mappings and analytical consumption. Impact inspection is explicit references only.

Quality counts always state their denominator. Quarantine for RetailSur is a historical summary (682, records inaccessible). Horizon contract violations are not labelled as quarantined rows.

Freshness requires an explicit policy. Unconnected Azure datasets evaluate to `unknown`, not stale. Alerts are derived with stable hashes; acknowledgement does not clear the condition.

## 8. Verification

- Backend: `python3 -m pytest -q` → **72 passed**.
- Frontend: lint, typecheck, production build — recorded in `evidence/sprint-07/`.
- Playwright: **25 passed**, including two Data Operations journeys — recorded in `evidence/sprint-07/e2e.txt`.
- Alembic: `0006_operations` revises `0005_entities`.

## 9. Security and provenance

Workspace membership on every operations route. Lineage nodes stay in-workspace. Viewers cannot register pipelines or acknowledge alerts. No credentials, URLs or raw enterprise rows in operational metadata. Foundry remains `not_configured`.

## 10. Definition of Done

Mandatory local items are met. Remote CI on this branch had not been inspected when this file was written.

## 11. Sprint 08 readiness

Operational context is available at `GET .../operations/context` for future investigations. Do not start Sprint 08 in this change set.
