# Data model

## Application models (Sprint 01)

Pydantic models in `app/schemas.py`:

- `HealthResponse`
- `SystemStatus` — environment, mode, provider availability
- `Capability` — id, state, provenance, notes
- `WorkspaceSummary` — id, title, kind, state
- `InvestigationReport` — batch counts, cases, provenance (existing investigation shape)
- `AgentAvailability` — available=false, reason=`not_configured`

Existing investigation case fields remain: agency, affected, agency_total, exception_rate, finding, recommendation, limitation, evidence rows (`unique_key`, `agency`, `complaint_type`, `status`, `closed_date`, `quality_reason`).

## Enterprise data (not owned by the app)

NYC 311 Silver/Quarantine Parquet (Azure). RetailSur Delta tables (Databricks). The app may later *reference* Gold metrics; it must not become the system of record.

## Future semantic architecture (Sprint 04+)

Object types, links, properties, metric definitions bound to a workspace. Not implemented.
