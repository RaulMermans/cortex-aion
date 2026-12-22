# Architecture

## Tracks

```text
┌─────────────────────────────────────────────────────────────┐
│ Track C — Cortex Aion (this repo)                           │
│  Next.js OS  →  FastAPI  →  DataProvider / AgentProvider    │
└────────────┬───────────────────────────────┬────────────────┘
             │ bounded reads                 │ future HTTP
             ▼                               ▼
   Track A Azure Data Platform      Track B Microsoft Foundry
   ADF · ADLS · Databricks          native Aion Agent
```

## Sprint 02–08 components

- **`apps/web`**: workspace-scoped OS shell (`/w/{slug}/…`). Talks only to the local API.
- **`app`**: FastAPI. Domain logic in `app/domain.py`. Application state in SQLite locally or PostgreSQL when deployed (ADR-018) via `app/db/`, `app/workspaces/`, `app/datasets/` and `app/ontology/`. Platform routers under `/api/v1/*`.
- **Runtime protection**: configuration checks (`app/config.py`), storage checks (`app/persistence.py`), process budgets (`app/limits.py`), JSON logs and request guard (`app/observability.py`), readiness (`app/health.py`) and backup (`app/backup.py`).
- **Data Hub**: metadata in the application database; bounded files under `CORTEX_DATA_STORAGE_PATH`; providers in `app/providers/local.py`. Azure is not queried.
- **Ontology**: workspace-scoped entity types, version-pinned mappings, relationships, metric definitions, validation and published revisions (ADR-009). Graph UI uses React Flow.
- **Intelligence**: execution of published metrics over local files and authorized connections (`app/intelligence/`), Overview KPIs and saved analytical views (ADR-010). Every result states its execution mode and source. End-to-end flow: `docs/architecture/ENTERPRISE_INTEGRATION.md`.
- **Entities**: read-first explorer (`app/entities/`) over published identity, mappings and one-hop relationships (ADR-011). Saved segments are query configuration only.
- **Operations**: read-only pipeline catalog, run evidence, lineage, quality aggregation, freshness and alerts (`app/operations/`, ADR-012). Data Factory runs observed through an authorized connection are stored apart from documented history. Lineage nodes for metrics and mappings are revision-qualified; historical dataset versions referenced by published semantics are not replaced by the current version.
- **Investigations**: workspace-scoped cases, immutable evidence snapshots, hypotheses, findings, decisions and reports (`app/investigations/`, ADR-013). Attachment resolves sources on the server. The agent can read captured figures, not notes or individual records.
- **Aion Agent**: conversations, server-side context assembly, read-only tool dispatch, evidence citations and an optional Foundry Responses bridge (`app/agent/`, `app/providers/foundry.py`, ADR-014). Function-call continuation is gated by `CORTEX_FOUNDRY_TOOLS_ENABLED`. Streaming is not implemented.
- **Integrations**: workspace connection registry and read-only adapters (`app/integrations/`, ADR-015). Bindings are operator-approved. Live Azure calls require `CORTEX_LIVE_INTEGRATIONS`. Status is observed, not inferred from env.
- **Governance**: typed action registry, persistent proposals, deterministic policy, Approval Center and audit (`app/governance/`, ADR-016). Approval never starts Azure jobs. One local follow-up execute path exists after explicit approval.
- **Customization**: workspace configuration version 2, templates, terminology, dashboard widgets, onboarding and Integration Hub (`app/workspaces/`, `app/customization/`, ADR-017). Templates never provision cloud resources.
- **Design system**: CSS tokens in `apps/web/app/globals.css` follow the product mark (charcoal, silver, orange). Workspace accent is identity-only. See `docs/design/SYSTEM.md`.
- **Public demonstration**: a separate default-deny profile over synthetic data with one temporary database per visitor (`app/public_demo.py`, ADR-019). A new operation is closed there until listed.
- **Providers**: `app/providers/` — process-level NYC 311 adapter (legacy) plus workspace-scoped resolver. Agent remains Foundry `not_configured` until the opt-in bridge is verified.
- **`azure/`**: Track A definitions. The product does not execute them.

## Request paths

| Client | Path | Behaviour |
|---|---|---|
| Web / tests | `GET /api/v1/health` | Liveness |
| Web | `GET /api/v1/system/status` | Mode, providers, env |
| Web | `GET /api/v1/capabilities` | Capability matrix |
| Web | `GET/POST /api/v1/workspaces` | Persistent workspace engine |
| Web | `GET /api/v1/modules` | Platform module registry |
| Web | `/api/v1/workspaces/{id}/sources|datasets…` | Data Hub |
| Web | `/api/v1/workspaces/{id}/ontology…` | Business ontology |
| Web | `/api/v1/workspaces/{id}/intelligence…` | Metric query, drill-down, saved views |
| Web | `/api/v1/workspaces/{id}/entities…` | Published entity records, relationships, segments, search |
| Web | `/api/v1/workspaces/{id}/operations…` | Pipelines, runs, lineage, quality, freshness, alerts, context |
| Web | `/api/v1/workspaces/{id}/investigations…` | Cases, evidence, hypotheses, findings, decisions, reports, agent context |
| Web | `/api/v1/workspaces/{id}/agent…` | Status, tools, context resolve, conversations, turns, events |
| Web | `/api/v1/integrations/bindings` and `/workspaces/{id}/connections…` | Operator bindings, connections, verify, assets, audit |
| Web | `/api/v1/workspaces/{id}/actions|proposals|governance…` | Action registry, proposals, policy, Approval Center, governance audit |
| Web | `GET /api/v1/templates` and `/workspaces/{id}/dashboard|onboarding|views|integrations/hub` | Templates, Overview widgets, onboarding, saved views, Integration Hub |
| Web | `PATCH /workspaces/{id}/configuration|preferences` and `POST .../templates/apply` | Workspace customization; template apply requires confirmation |
| Web / tests | `GET /api/v1/investigations/nyc311` | Legacy NYC 311 investigation report |
| Legacy | `GET /api/investigation` | Same report as nyc311 |
| Legacy | `GET /legacy` | Original `index.html` |

## What is not in the process

No PostgreSQL, Redis, Kafka, Kubernetes, vector DB, graph database, or LLM client in the default runtime. SQLite holds application state only (ADR-006, ADR-007, ADR-008, ADR-009, ADR-012, ADR-013, ADR-014, ADR-015, ADR-016, ADR-017).
