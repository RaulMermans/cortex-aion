# Sprint 05 completion report

Status: **complete**. Remote GitHub Actions inspected and successful on implementation commit `1d4d7c4`.

## 1. Executive summary

Sprint 05 turns published ontology revisions into bounded business intelligence. Horizon Hospitality KPIs are calculated from seeded synthetic datasets. RetailSur shows definition-only and unconnected states. Draft ontology edits do not leak into published semantic context or metric execution.

## 2. Baseline and branch

- Fetched `origin/main` at merge `bfb8df9` (PR #5, Sprint 04).
- Sprint 04 implementation head: `fee8aa3`. Cited remote CI run: `48954162298`.
- Branch: `cursor/sprint-05-business-intelligence-ac21`.

## 3. Semantic corrections

- Published `/ontology/context` reads the immutable revision snapshot. Live dataset availability is overlaid separately. Missing publications return `status: unpublished`.
- `many_to_one` unmatched references are evaluated from the foreign-key (source) side; uniqueness is required on the identity (target) side. `one_to_one` uses the same unmatched direction as `one_to_many` and requires uniqueness on both sides.
- RetailSur `recorded-net-revenue` and `average-ticket` are `definition_only` and never execute. Seed repair is non-destructive.
- Ordered filters use typed date/timestamp/numeric/text comparison shared with Data Hub preview.

## 4. Analytical architecture

Workspace → published revision → metric → entity → pinned dataset version → `local_bounded` provider → typed result with provenance. Databricks/Azure providers are explicit unavailable stubs (ADR-010). No cross-entity joins.

## 5. Horizon reference results

Independently reproduced from `app/datasets/horizon.py` and executed through the API:

| Metric | Result |
|---|---:|
| Total booking records | 40 |
| Unique guests with bookings | 24 |
| Net booking value, non-cancelled | EUR 7885.00 |
| Average net booking value, non-cancelled | EUR 262.8333 |
| Ancillary service transaction amount | EUR 996.00 |

These values are not hardcoded in UI components.

## 6. RetailSur readiness

Published metrics list correctly. Financial placeholders stay definition-only. Transaction count reports provider unavailable. No Horizon records or README euros appear.

## 7. Known limitations

- One mapped entity dataset per metric; no relationship-aware joins.
- Either categorical grouping or a time series, not both.
- ISO weeks, Monday start; source calendar dates; no invented timezone.
- Missing time buckets are omitted, not zero-filled.
- Local row bounds reuse Data Hub limits. Azure aggregation is not connected.
- Overview featured chart uses the first executable metric that has a category dimension.

## 8. Verification

- Backend: `python3 -m pytest -q` → **63 passed**.
- Frontend: lint, typecheck, production build passed.
- Playwright: existing smoke plus two Intelligence journeys passed (21 tests in the full local e2e run after locator fix).
- Alembic: `0004_intelligence` upgrades from `0003_ontology`.
- Evidence: `evidence/sprint-05/`.
- Remote CI (inspected): push run [`48955774234`](https://github.com/RaulMermans/cortex-aion/actions/runs/48955774234) and PR run [`48955790913`](https://github.com/RaulMermans/cortex-aion/actions/runs/48955790913) on `1d4d7c4`. Jobs `backend`, `frontend` and `smoke` all succeeded.
- A later docs-only commit (`8a159d6`) failed smoke: RetailSur Overview next-action copy raced after analytics loaded. The empty-metrics sentence is now stable after load, and smoke waits for `Definition only`.

## 9. Security and provenance

Workspace authorization, published-revision metric IDs, pinned dataset versions, no SQL, formula-safe CSV, drill-down through preview limits. Not production multi-tenant security.

## 10. Definition of Done

Mandatory items above are met. Remote CI on `1d4d7c4` was inspected and succeeded.

## 11. Sprint 06 readiness

Typed entity records and published mappings exist. Do not start CRM explorer in this change set.
