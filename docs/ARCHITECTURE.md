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

## Sprint 01 components

- **`apps/web`**: application shell, routing, investigation UX. Talks only to the local API.
- **`app`**: FastAPI. Domain logic in `app/domain.py`. Source adapters in `app/source.py`. Platform routers under `/api/v1/*`.
- **Providers**: `app/providers/` — data (demo | azure via existing adapter) and agent (unavailable Foundry stub).
- **`azure/`**: Track A definitions. The product does not execute them.

## Request paths

| Client | Path | Behaviour |
|---|---|---|
| Web / tests | `GET /api/v1/health` | Liveness |
| Web | `GET /api/v1/system/status` | Mode, providers, env |
| Web | `GET /api/v1/capabilities` | Capability matrix |
| Web | `GET /api/v1/workspaces` | Read-only catalog |
| Web / tests | `GET /api/v1/investigations/nyc311` | Investigation report |
| Legacy | `GET /api/investigation` | Same report as nyc311 |
| Legacy | `GET /legacy` | Original `index.html` |

## What is not in the process

No PostgreSQL, Redis, Kafka, Kubernetes, vector DB, or LLM client in the default runtime.

Application state vs enterprise data: ADR-006.
