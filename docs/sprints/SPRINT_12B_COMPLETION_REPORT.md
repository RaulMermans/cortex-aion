# Sprint 12B completion report

**Software complete and verified offline. No Azure service was contacted or changed.** Provider behaviour was tested with simulated answers, so this is not live Azure acceptance.

Baseline: `main` at `7a17b16`, whose CI and both deployments had passed. Branch: `feat/sprint-12b-enterprise-integration`.

## Gaps found in the audit

| # | Gap | Effect | Now |
|---|---|---|---|
| 1 | Live Gold was a separate endpoint | Its numbers never reached metrics, Overview or evidence | Backs published metrics |
| 2 | Databricks statements used `?` parameters, which its API does not support | Every filtered metric would fail | Named, typed parameters |
| 3 | Databricks rows were never turned into a value | A successful query still showed no result | Shared result contract |
| 4 | Unity Catalog could describe tables, Databricks SQL could query them, nothing joined the two | Registered live tables could never run | Joined by host and approved scope |
| 5 | Connected metrics ignored time grouping, currency checks and most filters | Wrong or incomplete answers | Same rules as local data |
| 6 | Data Factory runs were filtered by factory name against pipeline names | Every live run was dropped, and nothing displayed them | Shown in Pipelines |
| 7 | Data Factory messages were passed through | Could expose paths and account names | Error code only |
| 8 | The agent's workspace overview skipped the connection's agent permission | Data shown without consent | Same check everywhere |
| 9 | A failed read could be stored as live evidence, without currency or version | Misleading evidence | Marked unavailable; source kept |
| 10 | Freshness used the registration date | Old data looked fresh | Uses dates in the data |
| 11 | One status per connection | Verified looked like fully working | State per capability |
| 12 | The Operations overview could fail on SQLite when only some runs had an end time | Server error on the Pipelines page | Fixed |

## Implemented

Flows, mappings and provider limits are described in `docs/architecture/ENTERPRISE_INTEGRATION.md`. In short: one access rule, one metric path, one result contract, a one-click draft of three Gold metrics for the owner, observed Azure runs, connected sources in Data Quality, source labels across the interface, and evidence that keeps its source.

There is no database migration, no new required setting and no change to the registered agent tools (`azure/foundry/tools.readonly.json` is unchanged).

## Verification

| Check | Result | Command |
|---|---|---|
| Backend, SQLite and PostgreSQL 16 | 127 passed | `CORTEX_TEST_POSTGRES_URL=<url> python -m pytest -q` |
| Lint, type check, production build | passed | `npm run lint`, `npm run typecheck`, `npm run build` |
| Browser | 40 passed | `npm run test:e2e` |
| Containers: gateway denial, recreation, backup, database outage | passed | `scripts/durability_journey.sh` |

Five backend journeys and two browser scenarios were added. Two older tests were updated for the new query contract.

| Journey | Covered by | How the provider is simulated |
|---|---|---|
| A. RetailSur Gold, source to investigation | `test_gold_flows_from_source_to_investigation` | A local Delta table read by the real reader; only the Azure sign-in is replaced |
| B. Horizon, metric to approval request | `test_horizon_decision_journey` | Existing synthetic data |
| C. Stopped warehouse | `test_databricks_metric_is_governed_and_fails_closed` | HTTP answers are replaced; the test checks that nothing is started |
| Data Factory runs | `test_adf_runs_are_observed_apart_from_history` | HTTP answers are replaced |

Evidence: `evidence/sprint-12b/`. In `ui-live-metric-simulated.png` the "Live" value is simulated in the browser; it is not Azure data. Remote CI results are recorded in the pull request.

## Not verified

- Any live Gold, Databricks, Unity Catalog, Data Factory or Foundry call with this version.
- The generated SQL on a real warehouse. It follows the documented syntax but has only been checked as text.

## Known limitations

- Connected sources give totals only: no record lists, drill-down or row-level quality rules.
- Gold is read again for each request, within the existing size limits. There is no cache.
- Databricks groups are limited to 250, and Data Factory shows the last seven days.
- Observed runs are not deleted automatically.
- Rolling back after Gold is connected breaks the RetailSur connections page in the previous release. See the acceptance matrix.
- Sprint 12A limitations still apply: one identity, per-process limits, and temporary state in Azure until PostgreSQL is active.

## Operator handoff

Follow `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`. Activate PostgreSQL first, otherwise the published Gold metrics are lost when the container is replaced.

## Deferred

Executive dashboards, statistics and richer agent workflows (12C), public demo (12D), record access to live sources, scheduled observation of pipelines.

Sprint 12C is not started.
