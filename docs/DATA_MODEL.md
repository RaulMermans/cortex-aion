# Data model

## Application models (Sprint 02–09A)

Pydantic HTTP models live in `app/schemas.py`, `app/workspaces/schemas.py`, `app/datasets/schemas.py`, `app/ontology/schemas.py`, `app/intelligence/schemas.py`, `app/entities/schemas.py`, `app/operations/schemas.py`, `app/investigations/schemas.py` and `app/agent/schemas.py`. SQLAlchemy records live in `app/db/models.py`.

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

## Ontology models (Sprint 04)

Workspace-scoped metadata (ADR-009). One ontology per workspace. Definitions do not copy source records.

| Record | Role |
|---|---|
| `Ontology` | Working configuration; `current_revision` points at the last published snapshot |
| `EntityType` | Business object; optional confirmed identity property |
| `EntityProperty` | Semantic attribute (`identifier`, `text`, `currency_amount`, …) |
| `EntityDatasetMapping` | One primary mapping pinned to dataset + version |
| `PropertyMapping` | Property → `dataset_columns.id` on that version |
| `RelationshipType` | Typed link with cardinality `one_to_one` / `one_to_many` / `many_to_one` |
| `MetricDefinition` | Closed aggregation vocabulary; `definition_status` may be `executable` or `definition_only` |
| `OntologyRevision` | Immutable JSON snapshot consumed by analytics |
| `AnalyticalView` | Workspace-scoped saved query configuration and chart type; pins an ontology revision |
| `EntityPresentation` | Optional display and activity-date property per entity; not semantic meaning |
| `EntitySegment` | Saved entity query configuration pinned to a published revision; no copied source rows |

Published consumers use a selected revision, not the working draft. Analytics and entity exploration include provenance (revision, dataset version, content hash, provider).

## Operations models (Sprint 07)

| Record | Role |
|---|---|
| `PipelineDefinition` | Known process catalog; not an execution grant |
| `PipelineRun` | Read-only run evidence with explicit provenance; unknown fields stay null |
| `OperationalObservation` | Documented or observed facts (e.g. RetailSur reconciliation) |
| `FreshnessPolicy` | Explicit dataset interval and timestamp basis |
| `OperationalAlertAck` | Acknowledgement of a derived alert; does not clear the condition |

Profiles, contract validations and ontology revisions are referenced, not duplicated. Evidence provenance: `locally_observed`, `historical_documented`, `synthetic_demonstration`, `verified_live`, `unavailable`.

## Investigation models (Sprint 08)

| Record | Role |
|---|---|
| `Investigation` | Workspace case with lifecycle, business question, outcome and limitations |
| `EvidenceItem` | Immutable bounded snapshot; server-resolved; user notes labelled untrusted |
| `Hypothesis` | Unverified explanation with supporting/contradicting evidence ids |
| `Finding` | Attributed statement with assessment and limitations |
| `Decision` | Application record; superseding preserves earlier rationale; does not execute |
| `FollowUp` | Lightweight open/complete list |
| `InvestigationActivity` | Append-only application events, not a compliance audit |

Published consumers pin ontology revision and dataset version on evidence. Snapshots are size-bounded and do not copy enterprise datasets.

## Agent conversation models (Sprint 09A)

| Record | Role |
|---|---|
| `Conversation` | Workspace- and owner-scoped transcript; optional external Foundry reference |
| `ConversationMessage` | User/assistant/system content with delivery status |
| `AgentTurn` | Lifecycle of a provider invocation; stores a context snapshot |
| `AgentExecutionEvent` | Observable application/tool events, not model chain-of-thought |
