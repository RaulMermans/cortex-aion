# Sprint 04 completion report

Status: **complete**. Remote GitHub Actions inspected on implementation head `fee8aa3`: **success**.

## 1. Executive summary

Sprint 04 adds a workspace-scoped business ontology: entity types, version-pinned dataset mappings, relationships, metric definitions, validation, published revisions, a semantic context contract, and a visual editor with a React Flow graph. Horizon Hospitality ships a validated synthetic ontology. RetailSur ships a draft over documented, unconnected sources. NYC 311 is unchanged and is not an ontology target.

## 2. Baseline and final repository state

- Sprint 03 baseline: merge `25f402b` (PR #4), implementation head `804b340`, remote CI `48948885920`.
- Sprint 04 implementation branch: `cursor/sprint-04-business-ontology-f012`.
- Implementation head: `fee8aa3271c399913688d92d680d06b4b0997d36`.
- Pull request: [#5](https://github.com/RaulMermans/cortex-aion/pull/5), merged 2026-12-12 09:48 Europe/Madrid.
- Merge commit: `bfb8df9`.
- Inspected remote CI (head `fee8aa3`):
  - PR run `48954162298` — success (`backend`, `frontend`, `smoke`).
  - Push run `48954150789` — success.

## 3. Implemented functionality

- Persistent ontology models and Alembic revision `0003_ontology`.
- Entity CRUD, identity confirmation, property-to-column mapping.
- Relationship cardinalities and local referential checks.
- Metric definition registry (no execution engine).
- Dataset-version compatibility and explicit remapping.
- Validation: structural, mapping, data; unavailable ≠ pass.
- Immutable published snapshots; `/ontology/context` for future consumers.
- Horizon seed (excludes quality-issues) and RetailSur draft seed.
- Ontology workspace UI: graph, inspectors, editors, validation, revisions.
- Parquet ingest inspects metadata and reads bounded batches before accepting oversized files.

## 4. Architectural decisions

ADR-009: application ontology, version-pinned mappings, draft vs published snapshot, closed aggregation vocabulary. React Flow is used only for entity-type graphs.

## 5. Horizon and RetailSur status

- Horizon: Guest, Property, Booking, Service, Service transaction; four relationships; five metrics; local identity and relationship validation pass; quality-issues excluded from the published demonstration ontology.
- RetailSur: Customer (ERP), CRM identity (incomplete correspondence), Product, Store, Transaction; draft relationships; metric placeholders; `registered_not_connected`; no fabricated financial results.

## 6. Dataset-version compatibility

Mappings remain on the original version ID. A newer current version is flagged. Schema diff from Data Hub drives `needs_review`. Migration is an explicit API/UI action and revalidates.

## 7. Actual verification results

```text
python3 -m pytest -q                          # 58 passed
cd apps/web && npm run lint                   # exit 0
cd apps/web && npm run typecheck              # exit 0
cd apps/web && npm run build                  # Next.js 15.5.9, exit 0
cd apps/web && CI=true npx playwright test    # existing + 3 ontology journeys
```

New backend coverage: ontology persistence/publish, Horizon identity, invalid relationship/metric, version remap + isolation, viewer publish 403, Parquet row-limit. New Playwright: Horizon inspect/validate, author/publish, RetailSur unverified isolation.

Remote GitHub Actions on `fee8aa3`: workflow `ci`, jobs `backend`, `frontend`, and `smoke` all **success** (PR run `48954162298`, push run `48954150789`). This is distinct from merge commit `bfb8df9`.

## 8. Known limitations

- Metric results are not computed in the product UI.
- Composite identities are not supported.
- One primary dataset mapping per entity type.
- Local identity is not Entra ID.
- Parquet metadata checks do not eliminate decompression risk; batch reading still bounds accepted rows.

## 9. Security and provenance

No secrets or original RetailSur files. Cross-workspace IDs 404. Viewers cannot publish. Context contract excludes raw records and marks author text untrusted.

## 10. Definition of Done

Mandatory Sprint 04 criteria are met. Local verification and inspected remote CI on `fee8aa3` both succeeded.

## 11. Sprint 05 readiness

Published ontology revisions and metric definitions are available for a Business Intelligence engine. Do not start Sprint 05 in this change set.
