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

## Sprint 02–03 components

- **`apps/web`**: workspace-scoped OS shell (`/w/{slug}/…`). Talks only to the local API.
- **`app`**: FastAPI. Domain logic in `app/domain.py`. Application state in SQLite via `app/db/`, `app/workspaces/` and `app/datasets/`. Platform routers under `/api/v1/*`.
- **Data Hub**: metadata in SQLite; bounded files under `CORTEX_DATA_STORAGE_PATH`; providers in `app/providers/local.py`. Azure is not queried.
- **Providers**: `app/providers/` — process-level NYC 311 adapter (legacy) plus workspace-scoped resolver. Agent remains Foundry `not_configured`.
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
| Web / tests | `GET /api/v1/investigations/nyc311` | Investigation report |
| Legacy | `GET /api/investigation` | Same report as nyc311 |
| Legacy | `GET /legacy` | Original `index.html` |

## What is not in the process

No PostgreSQL, Redis, Kafka, Kubernetes, vector DB, or LLM client in the default runtime. SQLite holds application state only (ADR-006, ADR-007, ADR-008).
