# Live acceptance matrix

For the Azure operator. Automated tests replace Azure with simulated answers, so **every row below is pending** until someone observes it in the deployed application. Record the date and result, never values, account names or identifiers.

## Settings

| Capability | Settings on the API | Azure access |
|---|---|---|
| Gold | `CORTEX_AUTH=managed_identity`, `CORTEX_RETAILSUR_LIVE_ENABLED=1`, `CORTEX_RETAILSUR_STORAGE_ACCOUNT` | Existing read grant on the one Gold folder. Do not widen it. |
| Unity Catalog | `CORTEX_LIVE_INTEGRATIONS=1`, `CORTEX_DATABRICKS_HOST`, `CORTEX_DATABRICKS_ALLOWED_CATALOGS` | Browse on the approved catalog |
| Databricks SQL | the above plus `CORTEX_DATABRICKS_WAREHOUSE_ID`, `CORTEX_DATABRICKS_ALLOW_COMPUTE=1` | Use of the warehouse, select on the approved tables |
| Data Factory | `CORTEX_LIVE_INTEGRATIONS=1`, `CORTEX_ADF_SUBSCRIPTION_ID`, `CORTEX_ADF_RESOURCE_GROUP`, `CORTEX_ADF_FACTORY_NAME` | Read-only on the factory |

Leave a capability off if you do not want to accept it now.

## Checks

| # | Do this | Expect | Status |
|---|---|---|---|
| 1 | RetailSur → Intelligence → **Refresh live data** | Totals, Delta version and dates match the Gold table | pending |
| 2 | **Add Gold metrics to the draft**, then review and publish the ontology | Three Gold metrics listed as Live | pending |
| 3 | Open **Net revenue (Gold)** and group by month | Same total as check 1; EUR, version and dates shown | pending |
| 4 | Overview | A Gold widget shows the same number and says Live | pending |
| 5 | Ask Aion for net revenue (agent access allowed) | Same number, source and version named, evidence cited | pending |
| 6 | Add the metric to an investigation, then again after Gold changes | Two evidence items; the first is unchanged | pending |
| 7 | Set `CORTEX_RETAILSUR_LIVE_ENABLED=0` | Metric is Blocked, no number, other pages work | pending |
| 8 | Connections → Unity Catalog → Verify, discover, register a table | Column types are recognised | pending |
| 9 | Map and publish a metric; run it with the warehouse **already running** | A live result, one statement in the query history | pending |
| 10 | Run it with the warehouse **stopped** | Unavailable; the warehouse stays stopped | pending |
| 11 | Pipelines → **Check for runs** | Recent runs match Azure; historical evidence unchanged | pending |
| 12 | After check 3, open the RetailSur command center and choose a period | Figures match Intelligence; a comparison appears only if the data covers both periods | pending |
| 13 | Select a point in a chart, **Explain with Aion**, then Send (one agent turn) | The answer uses the selected value and cites it | pending |

Check 9 uses warehouse compute that you started. Nothing here starts a warehouse or a pipeline.

## Before merging and when rolling back

- Merging deploys both applications. This sprint adds no database migration and no required setting.
- Until PostgreSQL is active, connections and published Gold metrics are lost when the API container is replaced. See `PERSISTENCE_RECOVERY.md`.
- The previous release does not know the Gold connection type. If you roll back after check 2, the RetailSur connections page fails in the old release until you return to this version or restore a backup taken before it.
