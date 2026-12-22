# Enterprise integration

How a business number travels from an approved source to a reviewed decision. Implemented in Sprint 12B. Live Azure acceptance is tracked separately in `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`.

## The flow

```text
operator binding → workspace connection → registered dataset → published ontology
      → semantic engine → one result → Intelligence · Overview · agent tools
                                     → evidence → investigation → proposal → human review
```

| Step | Code | Rule |
|---|---|---|
| Can this source answer? | `app/integrations/access.py` | Checks workspace, connection, approved resource, capability and operator switches on every request |
| Provider call | `IntegrationService._call` | The only path to a provider: budget, time limit, safe error, observation, log |
| Metric execution | `IntelligenceService.query` | The only path for every consumer |
| Evidence | `app/investigations/evidence.py` | Resolved on the server and stored as an unchanging snapshot |

Browsers and the agent send metric and property identifiers. They cannot send SQL, URLs, table names or provider operations.

## The result

Every consumer receives the same `AnalyticalResult`: metric and definition, ontology revision, value or groups, unit and currency, filters, source resource and version, read time, data dates, warnings, truncation, evidence reference and an `execution_mode`:

| Mode | Meaning |
|---|---|
| `live` | Read now from an authorized Azure source |
| `historical` | From documented past evidence |
| `synthetic` | From a labelled fixture |
| `uploaded` | From a file a person imported |
| `definition_only` | Defined but not executable |
| `unavailable` | The source could not answer |
| `blocked` | A policy or operator setting prevents it; `reason_code` says which |

`unavailable` and `blocked` never carry a value.

## Analysis on top of the result

`AnalysisService` (`POST /intelligence/analyze`) runs the same metric query for the period and the one before it, then adds the comparison, contributing groups, statistics and findings. It has no data access of its own, so permissions, limits and source labels stay those of the query. Rules: `docs/STATISTICAL_METHODS.md`.

| Capability | Local datasets | Connected sources |
|---|---|---|
| Period comparison, trend, unusual values, correlation | Yes | Yes, when the source has a date |
| Contributing groups | Yes | Yes, one grouping at a time on Databricks |
| Split by a second category | Yes | Gold only |
| Distribution of individual records, record list | Yes | No, totals only |

Answers from connected sources are reused for two minutes within one process, after authorization. Refresh always reads again. The command center, Studio, reports and Aion's context use the same service. Reports (`POST /reports/render`) are calculated on request and not stored.

## What each provider can do

| Provider | Describe tables | Run metrics | Browse records | Observe runs |
|---|---|---|---|---|
| RetailSur Gold (`delta_gold`) | yes, one table | yes, bounded rows aggregated by the local engine | no | no |
| Unity Catalog | yes | through a Databricks SQL connection on the same host | no | no |
| Databricks SQL | no | yes, one aggregate statement; only if compute is allowed and the warehouse is already running | no | no |
| ADLS Gen2 | containers and files | no | bounded preview | no |
| Data Factory | no | no | no | yes, last 7 days |
| Synthetic | yes | yes | no | yes |

Connected sources answer with totals only. The Entity Explorer says so instead of listing rows.

## RetailSur Gold mapping

One Gold row is **one day, one store and one category**. It is not a transaction, ticket or customer.

| Metric | Definition | Unit |
|---|---|---|
| Net revenue (Gold) | sum of `facturacion_neta` | EUR |
| Gross margin (Gold) | sum of `margen_bruto` | EUR |
| Daily summary rows (Gold) | count of rows | none |

Dimensions: date, category, store. `completitud_pct` is reported as a coverage warning. A day without rows is unknown, not zero. Customer and product analysis is not possible from this table and is not offered.

An owner adds these definitions with one action in Intelligence. They go into the ontology **draft**; publishing stays a human decision. Repeating the action changes no existing entity or metric.

## Provenance

- Evidence stores the value with its currency, source, version, data dates and read time. A later read creates new evidence and never edits the old.
- A failed read is recorded as `unavailable`, not as evidence from the source it could not reach.
- Freshness of a connected source uses the last date in the data. The registration date is not used. Without a successful read it is unknown.
- Observed Data Factory runs are stored as operational observations, separate from documented run history. Only the error code is kept, because messages can contain paths and account names.

## Agent

Tool names and input schemas did not change, so the registered Foundry agent needs no new version. Tool results now add the mode, reason, source and version, plus connection readiness. A connection must allow agent access before the agent can use it or see its runs. The agent has no tool to approve or execute a proposal.

When a person selects something on screen and sends a question, the browser sends only the reference: metric, filters, period and point. The server calculates the observation again under the agent's permission and gives Aion the value, the comparison, up to 14 values around it and the findings, with an evidence id it can cite.
