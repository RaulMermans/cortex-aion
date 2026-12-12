# Data model

## Application models (Sprint 02–03)

Pydantic HTTP models live in `app/schemas.py`, `app/workspaces/schemas.py` and `app/datasets/schemas.py`. SQLAlchemy records live in `app/db/models.py`.

Workspace fields: `id`, `slug`, `name`, `description`, `industry`, `kind`, `status`, timestamps, `configuration_version`, visual settings, versioned `WorkspaceConfiguration`.

Configuration is typed: enabled modules, data/agent provider references (no secrets), bounded metadata, preferences.

Lifecycle (`active`/`archived`) is separate from data provenance, provider connectivity and module implementation status.

Membership: local identity + role (`owner`, `editor`, `viewer`).

Preferences: preferred workspace for the local identity.

Platform contracts retained: `HealthResponse`, `SystemStatus`, `Capability`, `InvestigationReport`, `AgentAvailability`.

## Data Hub models (Sprint 03)

Workspace-scoped, typed records — not a single JSON blob:

| Record | Role |
|---|---|
| `DataSource` | Logical origin (local upload, synthetic fixture, Azure Data Lake, Databricks) |
| `Dataset` | Named collection; `slug` unique per workspace |
| `DatasetVersion` | Immutable snapshot or external reference; unknown counts are `null`, not zero |
| `DatasetColumn` | Stable column id, original vs inferred type, potential identifier flag |
| `DataProfile` | Exact structural statistics for an accessible version |
| `DataContract` | Revisioned structural rules plus validation results |

Local tabular bytes live under `CORTEX_DATA_STORAGE_PATH`, not in SQLite (ADR-008). External references store metadata only.

## Enterprise data (not owned by the app)

NYC 311 Silver/Quarantine Parquet (Azure). RetailSur Delta tables (Databricks). The app may later *reference* Gold metrics; it must not become the system of record.

## Future semantic architecture (Sprint 04+)

Object types, links, properties, metric definitions bound to a workspace. Not implemented.
