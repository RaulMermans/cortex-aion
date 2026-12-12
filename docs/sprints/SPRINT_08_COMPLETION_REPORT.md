# Sprint 08 completion report

Status: **complete locally**. Remote GitHub Actions not yet inspected at the time of this report.

## 1. Executive summary

Sprint 08 adds a workspace-scoped Business Investigations & Decision Center. Users can open a case, attach server-resolved evidence from Intelligence, Entities, Data Hub and Operations, record hypotheses, findings, decisions and follow-ups, inspect activity, and export Markdown/JSON reports. The future Foundry agent receives a typed context contract and remains `not_configured`.

NYC 311 is not migrated into the product investigation model. Its legacy report route is unchanged.

## 2. Baseline

- Fetched `origin/main` at merge `c7dac4f` (PR #9, Sprint 07). Implementation head cited in the brief: `b4c368b`.
- Working tree was clean on `main`. Branch: `cursor/sprint-08-business-investigations-61e5`.
- Latest application migration before this sprint: `0006_operations`.

## 3. Targeted Sprint 07 corrections

- **Lineage:** dataset-version nodes include historical versions referenced by published semantics and saved views/segments, not only `current_version_id`. Metric and mapping nodes are revision-qualified.
- **Published mapping alerts:** published observations come from published snapshots. Draft mapping rows are labelled as draft.
- **External provenance:** ordinary `external_reference` sources are `unavailable`, not `historical_documented`.
- **Seeding:** `_enable_modules_once` uses `ops_modules_initialized` and does not re-enable modules after user disablement. Investigation seeding is keyed and does not overwrite user records.

## 4. Investigation architecture

SQLite records (ADR-013): `Investigation`, `EvidenceItem`, `Hypothesis`, `Finding`, `Decision`, `FollowUp`, `InvestigationActivity`. Lifecycle: open → investigating → awaiting_evidence → resolved → archived. Resolution requires an outcome, limitations, and a decision or an explicit no-decision reason.

A recorded decision is an application record. It does not approve or execute an external action.

## 5. Evidence snapshots

The browser names a resource. The backend authorizes, resolves and stores a bounded snapshot (size-capped JSON). Snapshots are not overwritten. Provenance reuses the operations vocabulary. Manual notes are `user_provided` and untrusted.

## 6. RetailSur demonstration

Seeded investigation **Incomplete store coverage — October 31, 2026** from documented historical observations (`105,275 = 1,500 + 103,093 + 682`; 30/40 stores on 31 Oct). Hypotheses (incomplete export, delayed ingestion, missing store extracts) and the proposed decision are labelled demonstration content. They are not established causes or a RetailSur business decision.

## 7. Horizon demonstration

Seeded investigation **Investigate structural data contract violations** from the actual local evaluation of the synthetic Quality Issues contract. Provenance is locally observed over synthetic data, distinct from the synthetic failed pipeline fixture.

## 8. Verification

Recorded under `evidence/sprint-08/` after the local run.

- Backend: `python3 -m pytest -q` → **77 passed**.
- Frontend: lint, typecheck, production build — passed.
- Playwright: **27 passed**, including two investigation journeys.
- Alembic: `0007_investigations` revises `0006_operations` (head after upgrade).

## 9. Security and provenance

Workspace membership on every investigation route. Evidence IDs cannot be borrowed across investigations or workspaces. Viewers inspect; editors/owners mutate. Historical snapshots do not bypass current membership when opening sources. No LLM, no URL fetch, no Azure credentials.

## 10. Definition of Done

Mandatory local items are met. Remote CI on this branch had not been inspected when this file was written.

## 11. Sprint 09 readiness

`GET .../investigations/{id}/context` returns bounded references, untrusted user-text flags, available future tool names and `agent_status: not_configured`. Do not start Sprint 09 in this change set. Do not configure Foundry tools here.
