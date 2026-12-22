# Live acceptance, 22 December 2026

Private Azure instance, `0.9.0-rc.1` (commit `968a97e`), operated through the browser with the owner's own sign-in. Workspace: RetailSur. Figures and screenshots are kept by the operator, not in this public repository.

RetailSur Gold is academic data for October 2026, not current business activity.

## Results

| Capability | Expected | Observed | Status |
|---|---|---|---|
| Azure frontend | Owner only | Owner signs in; signed-out requests get 401. A second account was not tried | Pass |
| Gold live read | Authorized data | Read succeeded, Delta version 0, October 2026 | Pass |
| Workspace connection | Registered once | One connection, verified, Aion access limited to the one Gold table | Pass |
| Ontology publication | Executable metrics | Revision 2 with three live metrics; earlier definitions unchanged | Pass |
| Executive dashboard | Correct values | Executive, Finance and Analyst match the source. Operations fails | Fail (defect 1) |
| Analytics Studio | Consistent metrics | Totals equal the direct read; day, category and store add up exactly | Pass |
| Foundry agent | Live response with tools | Three turns completed with exact figures; one chose the wrong metric | Pass with defects 2 and 3 |
| Contextual Aion | Selected point cited | Recalculated by the server, used and cited | Pass |
| Investigations | Evidence preserved | Value, source version, ontology revision and coverage limit stored | Pass |
| Governance | Policy enforced | Running an unapproved proposal was refused; pipeline reruns are blocked | Pass |
| Persistence | Durable state | SQLite in the container, reported as `ephemeral` | Pending |

Three paid turns were used. The test investigation was archived and its proposal cancelled. Nothing was approved.

## Defects found

Fixed on the branch `fix/live-acceptance-hotfix`. Offline tests only: the fixes have not been observed live.

1. The Operations view answers 500 when a pipeline run is recorded, and the page then hides the view selector. A panel passed a whole evidence record where a label was expected.
2. Aion could choose the definition-only "Recorded net revenue" over the live "Net revenue (Gold)". Its context did not say which metrics can be calculated. It now does, and a refused metric names the usable ones. Whether the model then chooses correctly needs one live turn.
3. One citation marker holding several sources was shown as raw text.
4. The Overview drew the low last day without saying that its store coverage is incomplete. It now shows the limit, and the warning names the day.
5. The Integration Hub kept Foundry as unverified after successful turns.
6. In Intelligence, "Run analysis" was cut off when the Aion panel was open.

Known and left: `/api/v1/system/status` still describes Foundry as unverified, because it does not read workspace turns. The Aion page shows the observed state.

## Azure configuration still missing

- PostgreSQL and mounted dataset files (`docs/integrations/PERSISTENCE_RECOVERY.md`). Until then **every new container, including each deployment, erases the Gold connection, the published revision and all conversations**. Repeat the Gold steps in `RETAILSUR_LIVE_GOLD.md` afterwards.
- Databricks SQL, Unity Catalog and Data Factory settings, listed in `LIVE_ACCEPTANCE_MATRIX.md`. ADLS file browsing also has no binding.
