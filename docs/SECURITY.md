# Security

Sprint 02 is a local developer workspace with a **server-controlled local identity**. Do not expose it on a public network. This is not production multi-tenant security.

## Current controls

- Local identity comes from process configuration (`CORTEX_LOCAL_IDENTITY_ID`), never from an untrusted request header or body.
- Workspace membership and roles (`owner` / `editor` / `viewer`) are enforced in the API. Frontend hiding is not sufficient.
- Archived workspaces cannot be selected or mutated until restored.
- Azure access via Entra only; no keys or SAS in code. Workspace settings must not store secrets.
- Investigation errors log exception type only; response body is generic 503.
- Frontend holds no cloud credentials. `NEXT_PUBLIC_*` is limited to the API base URL.
- `.env` is gitignored. Application SQLite files are gitignored.
- Default native services bind to `127.0.0.1`. Compose publishes ports on localhost.

## Threat notes

| Risk | Mitigation now | Later |
|---|---|---|
| Secret commit | gitignore, public-repo review | secret scanning in CI |
| Demo mistaken for live | provenance in API and UI | workspace policy |
| SSRF via storage account | account name charset check; path prefix `nyc311/` | allowlists |
| Workspace cross-talk | server-side membership + workspace IDs | Entra / real tenancy |
| Agent prompt injection | agent not connected | Foundry + action governance |
| Unauthenticated public bind | localhost default | reverse proxy + Entra |

## Workspace isolation

Implemented for local development only. Isolation tests prove configuration and authorization boundaries in-process. They do **not** establish production-grade multi-tenant security.
