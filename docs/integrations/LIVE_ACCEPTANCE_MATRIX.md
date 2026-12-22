# Live acceptance matrix

For the Azure operator. "Passed offline" means automated tests with simulated or local services. It is never evidence that something works in Azure. Record dates and results here, never values, account names or identifiers.

Statuses: Passed offline, Passed live, Pending operator, Blocked, Not applicable.

## Summary for 0.9.0-rc.1

| # | Check | Offline | Live |
|---|---|---|---|
| 1 | Latest API image running | Passed offline | Passed live |
| 2 | Latest web image running | Passed offline | Passed live |
| 3 | Owner sign-in | Passed offline (simulated identity) | Passed live |
| 4 | Anonymous and other accounts refused | Passed offline | Pending operator (signed-out part passed live) |
| 5 | State survives a restart | Passed offline | Blocked |
| 6 | Backup and restore | Passed offline | Pending operator |
| 7 | RetailSur Gold metric | Passed offline (simulated source) | Passed live |
| 8 | Databricks metric | Passed offline (simulated source) | Pending operator (not configured) |
| 9 | Stopped warehouse | Passed offline (simulated source) | Pending operator (not configured) |
| 10 | Data Factory runs | Passed offline (simulated source) | Pending operator (not configured) |
| 11 | Foundry conversation, text only | Passed offline (simulated agent) | Pending operator |
| 12 | Foundry with tools and citations | Passed offline (simulated agent) | Passed live, with defects |
| 13 | Selected chart point reaches Aion | Passed offline (simulated agent) | Passed live |
| 14 | Displayed figures match the source | Passed offline (local data) | Passed live, with defects |
| 15 | Investigation and governance workflow | Passed offline | Passed live |
| 16 | Public demonstration is isolated | Passed offline (containers) | Pending operator |
| 17 | Public address works without an Azure account | Not applicable | Pending operator |

Live results are from 22 December 2026 on `0.9.0-rc.1`: `docs/releases/LIVE_ACCEPTANCE_2026-12-22.md`.

## Settings for the live sources

| Capability | Settings on the API | Azure access |
|---|---|---|
| Gold | `CORTEX_AUTH=managed_identity`, `CORTEX_RETAILSUR_LIVE_ENABLED=1`, `CORTEX_RETAILSUR_STORAGE_ACCOUNT` | Existing read grant on the one Gold folder. Do not widen it |
| Unity Catalog | `CORTEX_LIVE_INTEGRATIONS=1`, `CORTEX_DATABRICKS_HOST`, `CORTEX_DATABRICKS_ALLOWED_CATALOGS` | Browse on the approved catalog |
| Databricks SQL | the above plus `CORTEX_DATABRICKS_WAREHOUSE_ID`, `CORTEX_DATABRICKS_ALLOW_COMPUTE=1` | Use of the warehouse, select on the approved tables |
| Data Factory | `CORTEX_LIVE_INTEGRATIONS=1`, `CORTEX_ADF_SUBSCRIPTION_ID`, `CORTEX_ADF_RESOURCE_GROUP`, `CORTEX_ADF_FACTORY_NAME` | Read-only on the factory |

Leave a capability off if you do not want to accept it now, and mark its check Not applicable.

## Private instance

Fill in "Observed live" with a date and one sentence.

| # | Needs | Do this | Expect | Offline evidence | Limits | Observed live |
|---|---|---|---|---|---|---|
| 1 | Merge, automatic deployment | Settings → system status | Version `0.9.0-rc.1`; the image digest in Azure equals the one in the `api-container` summary | Image built and started in CI | CI does not contact Azure on a pull request | 2026-12-22: version 0.9.0-rc.1; the deployment job confirmed the published image and a ready revision. |
| 2 | Same | Compare the digest with the `web-container` summary | Equal; the Command Center opens | Image built and started in CI | | 2026-12-22: deployment job succeeded for the same commit; Command Center opens. |
| 3 | `CORTEX_WEB_ALLOWED_PRINCIPAL_ID`, `CORTEX_WEB_PUBLIC_ORIGIN`, GitHub sign-in | Open the address signed out | GitHub sign-in, then the product | `web-container` smoke test | Real OAuth cannot be tested offline | 2026-12-22: the owner signed in through GitHub and reached the product. |
| 4 | Same | Open it in a private window, then with another GitHub account | Sign-in page, then "Access denied" | `web-container` smoke test | | 2026-12-22: four addresses, API included, answered 401 when signed out. A second GitHub account was not tried. |
| 5 | PostgreSQL and mounted files, see `PERSISTENCE_RECOVERY.md` | Create a conversation, restart the revision | It is still there; readiness shows `durable` | `scripts/durability_journey.sh` | Without PostgreSQL this check is Blocked | 2026-12-22: readiness reports SQLite and `ephemeral`; no PostgreSQL is connected. No restart was made. |
| 6 | Same, plus a backup folder | Create, verify, and restore into a new empty database | Counts match; a known conversation opens | `tests/test_hardening.py` | Do not restore over the live database | |
| 7 | Gold | RetailSur → Intelligence → Refresh live data. Add the Gold metrics to the draft, publish, open Net revenue (Gold) | Total, currency, version and dates match the Gold table; label says Live | `tests/test_enterprise_integration.py` | Daily totals only | 2026-12-22: read, registered, published as revision 2 and run. Total, dates, currency and version equal the direct read; day, category and store breakdowns add up to it. |
| 8 | Databricks SQL | Register a table, publish a metric, run it with the warehouse **already running** | A live result and one statement in the query history | Same | Uses compute you started | 2026-12-22: no Databricks setting on the API. |
| 9 | Databricks SQL | Run the same metric with the warehouse **stopped** | Unavailable, no number, the warehouse stays stopped | Same | | 2026-12-22: same. |
| 10 | Data Factory | Pipelines → Check for runs | Recent runs match Azure; historical evidence unchanged | Same | Nothing here can start a run | 2026-12-22: no Data Factory setting on the API. |
| 11 | Foundry | Ask Aion a question that needs no data | An answer; one turn counted | `tests/test_agent.py`, `tests/test_foundry_provider.py` | Uses one paid turn | |
| 12 | Foundry with tools | Ask for a Horizon metric | The figure matches Intelligence and the citation opens | Same | Uses one paid turn | 2026-12-22: tools ran and figures equal Intelligence. When asked for "recorded net revenue", Aion chose the definition-only placeholder; asked by exact name it was right. See the live report. |
| 13 | Foundry | Select a chart point, Explain with Aion, Send | The answer uses the selected value and cites it | `e2e/executive.spec.ts` | Uses one paid turn | 2026-12-22: the selected day was recalculated by the server, and the answer used and cited it. |
| 14 | Gold | Choose a period in the RetailSur Command Center | Figures match Intelligence and the source; a comparison appears only if data covers both periods | `test_one_figure_is_the_same_on_every_surface` | | 2026-12-22: figures match on Overview, Intelligence, Aion and evidence; an incomplete comparison was refused. The Operations view failed. See the live report. |
| 15 | None | Finding → investigation → evidence → proposal → decision | The audit names each step; nothing changes in Azure | `e2e/executive.spec.ts`, `e2e/governance.spec.ts` | Same person proposes and approves | 2026-12-22: observation, investigation, evidence and proposal. Running it before approval was refused; it was then cancelled, so the approval step itself was not exercised. |

Also worth checking once with Gold connected: set `CORTEX_RETAILSUR_LIVE_ENABLED=0`. The metric must become Blocked with no number, and other pages must keep working.

## Public demonstration

| # | Needs | Do this | Expect | Offline evidence | Limits | Observed live |
|---|---|---|---|---|---|---|
| 16 | Separate environment, see `PUBLIC_DEMO_DEPLOYMENT.md` | Run `scripts/verify_public_demo.sh <address>`; confirm no identity, one replica and internal API ingress | "Public demonstration checks passed." | Same script against the containers in CI; `tests/test_public_demo.py` | Network separation can only be confirmed in Azure | |
| 17 | Same | Open the address on a device never signed in to Azure | The entry page, then the Command Center, over HTTPS | None | | |

## Rolling back

- This release adds no migration, so the previous images can be redeployed.
- Releases before 12B do not know the Gold connection type. After check 7, their RetailSur connections page fails until you return to a newer release.
- Without PostgreSQL, published Gold metrics are lost whenever the API container is replaced.
