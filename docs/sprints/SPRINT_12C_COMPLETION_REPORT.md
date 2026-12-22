# Sprint 12C completion report

**Software complete and verified offline. No Azure service was contacted or changed.** Aion's answers were not evaluated with the real Foundry agent, and live sources were simulated.

Baseline: `main` at `dde1fc7`. Branch: `feat/sprint-12c-executive-intelligence`. The audit is in `docs/design/EXECUTIVE_EXPERIENCE.md`.

## Implemented

| Area | Result |
|---|---|
| Command center | Figures with earlier period, trend and coverage; main chart; breakdown; findings; attention list; questions for Aion |
| Analytics Studio | Immediate result, periods, comparison, split, seven chart forms, table, filters, shareable address, saved views, exports |
| Statistics | Summary, distribution, moving average, direction, unusual values, correlation, each with minimum sizes and stated limits |
| Findings | Five fixed rules with method, evidence and limits; kept apart from Aion's text |
| Aion | Available from seven areas. Receives the selected point, the values around it, the comparison and the findings |
| Workflow | A finding opens its own investigation with captured evidence, then a proposal that waits for a person |
| Reports | Assembled from results, investigations, operations, notes and stored Aion answers; print, Markdown and JSON |
| Views | Executive, Finance, Operations, Analyst |
| Navigation | Grouped as Business, Data and Administration; all routes unchanged |

New endpoints: `POST /intelligence/analyze`, `POST /intelligence/relationship` and `POST /reports/render`, all under `/api/v1/workspaces/{id}`. The dashboard endpoint accepts a period and a comparison.

## Problems found and fixed

- Selected context was dropped before it reached Foundry, so Aion never saw what the person was looking at.
- Dashboards calculated the same metric more than once. Answers from connected sources are now reused for two minutes, and refresh reads again.
- Attaching a finding preselected an unrelated investigation. It now starts a new one unless another is chosen.
- Evidence showed amounts without currency and did not link back to its analysis.
- Incomplete weeks looked like a fall in the business.

## Change to demonstration data

Horizon gains a synthetic "Daily operations" dataset (2,352 rows, April 2024 to April 2025) with three planted events, because 40 bookings cannot support statistics. It adds three metrics: room revenue, rooms sold and average occupancy.

An existing Horizon workspace receives them at startup as ontology revision 2, **only if nobody has edited its ontology**. This was tested by opening databases created by the previous version: saved views, investigations and an edited ontology were kept.

There is no database migration, new required setting or Foundry tool change.

## Verification

| Check | Result | Command |
|---|---|---|
| Backend, SQLite and PostgreSQL 16 | 133 passed | `CORTEX_TEST_POSTGRES_URL=<url> python -m pytest -q` |
| Lint, type check, production build | passed | `npm run lint`, `npm run typecheck`, `npm run build` |
| Browser | 43 passed | `npm run test:e2e` |
| Containers: gateway denial, recreation, backup, database outage | passed | `scripts/durability_journey.sh` |
| Upgrade from the previous version's database | passed | Manual, SQLite |

Six backend scenarios and three browser journeys were added. Older browser tests were updated for the new screens. Figures are compared with totals calculated separately from the source file. Screenshots are in `evidence/sprint-12c/`. Remote CI results are recorded in the pull request.

## Not verified

- Any answer from the real Foundry agent with the new context.
- The command center on live Gold or Databricks data.
- Screen readers, and browsers other than Chromium.

## Known limitations

- Connected sources give totals only. There are no record distributions or record lists for them, and Databricks supports one grouping at a time.
- RetailSur shows no numbers until its Gold source is connected and published. Without it, the command center explains what is missing.
- A report outline is stored in one browser. Reports are not saved or shared on the server, and numbers can change when the source changes. Export a report to keep it.
- When Aion looks up an investigation through its tools, it receives evidence titles, not the captured values.
- Reuse of answers is per process, like the other limits from Sprint 12A.
- The limitations of Sprints 12A and 12B still apply.

## Operator handoff

1. Review and merge. Merging deploys both applications.
2. Open the Horizon command center. If its ontology was never edited, it should show room revenue.
3. With Foundry connected, select a point in a chart, choose Explain with Aion and send. Check that the answer uses the selected value and cites it. This uses one agent turn.
4. After the Gold checks in `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`, open the RetailSur command center and compare its figures with the source.

## Deferred

Public demo and release (12D), stored or scheduled reports, forecasting, record access to live sources.
