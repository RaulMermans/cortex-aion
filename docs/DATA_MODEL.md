# Data model

## Application models (Sprint 02)

Pydantic HTTP models live in `app/schemas.py` and `app/workspaces/schemas.py`. SQLAlchemy records live in `app/db/models.py`.

Workspace fields: `id`, `slug`, `name`, `description`, `industry`, `kind`, `status`, timestamps, `configuration_version`, visual settings, versioned `WorkspaceConfiguration`.

Configuration is typed: enabled modules, data/agent provider references (no secrets), bounded metadata, preferences.

Lifecycle (`active`/`archived`) is separate from data provenance, provider connectivity and module implementation status.

Membership: local identity + role (`owner`, `editor`, `viewer`).

Preferences: preferred workspace for the local identity.

Platform contracts retained: `HealthResponse`, `SystemStatus`, `Capability`, `InvestigationReport`, `AgentAvailability`.

## Enterprise data (not owned by the app)

NYC 311 Silver/Quarantine Parquet (Azure). RetailSur Delta tables (Databricks). The app may later *reference* Gold metrics; it must not become the system of record.

## Future semantic architecture (Sprint 04+)

Object types, links, properties, metric definitions bound to a workspace. Not implemented.
