# Sprint 06 completion report

Status: **complete locally**. Remote GitHub Actions not yet inspected at the time of this report.

## 1. Executive summary

Sprint 06 adds a read-first, ontology-driven Entity Explorer. Horizon guests, properties, bookings, services and service transactions share the same generic table and record inspector. RetailSur lists published entity definitions and explains why records are not available. NYC 311 is unchanged as legacy.

## 2. Baseline

- Fetched `origin/main` at merge `8668cb0` (PR #7, Sprint 05).
- Sprint 05 implementation commit: `1d4d7c4`. Last observed PR head: `0dec6b0`.
- Inspected merge CI: push run [`48962621770`](https://github.com/RaulMermans/cortex-aion/actions/runs/48962621770) **success** (`backend`, `frontend`, `smoke`).
- Working tree was clean. Branch: `cursor/sprint-06-entity-explorer-e0ca`.

## 3. Sprint 05 pre-flight corrections

- Published metric views no longer read the working `MetricDefinitionRecord`. Historical RetailSur placeholders remain non-executable by workspace + slug when they are still count-without-measure (documented compatibility).
- Monetary aggregation refuses mixed known/unknown currencies (`unresolved_currency`). Horizon EUR totals are unchanged.
- Decimal equality uses numeric comparison (`10.0` equals `10.00`). Identifiers such as `0010` and `10` stay distinct. Non-finite decimals are rejected.
- Drill-down validates properties, filters, grouping and date fields the same way as metric execution (HTTP 422 instead of an internal exception).

## 4. Entity architecture

Workspace → published revision → entity → confirmed identity → pinned dataset version → `local_bounded` records. SQLite stores segments and display preferences only (ADR-011). Module id `customers` is preserved; the display name is **Entities**.

## 5. Relationships, intelligence, segments

- Direct and inverse one-hop navigation from published relationship definitions.
- Contextual metrics call `IntelligenceService.query` with an explicit scope filter.
- Timeline entries are dated source records, labelled by the date property used.
- Saved segments pin `ontology_revision_id`. Object search is bounded to identity and display properties.
- `GET .../context` is the future Foundry contract; `agent_status` is `not_configured`.

## 6. Horizon and RetailSur

Horizon: 24 guests, bookings, properties, services and transactions are explorable. Guest G-0001 related bookings and scoped booking counts agree with Intelligence.

RetailSur: published Customer/Product/Store/Transaction definitions; readiness `registered_not_connected`; no Horizon rows.

## 7. Verification

- Backend: `python3 -m pytest -q` → **67 passed**.
- Frontend: lint, typecheck, production build passed.
- Playwright: existing journeys plus two Entity Explorer journeys passed (**23** tests in the full local run after locator fixes).
- Alembic: `0005_entities` upgrades from `0004_intelligence`.
- Evidence: `evidence/sprint-06/`.

## 8. Security and provenance

Workspace authorization, published-revision entity IDs, no SQL, no copied enterprise rows, no Azure credentials. Local isolation is not production multi-tenant security.

## 9. Definition of Done

Mandatory local items are met. Remote CI on this branch had not been inspected when this file was written; the PR description records the later inspection if available.

## 10. Sprint 07 readiness

Entity records and provenance exist. Do not start Data Operations in this change set.
