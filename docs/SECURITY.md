# Security

Sprint 01 is a local, unauthenticated developer workspace. Do not expose it on a public network.

## Current controls

- No auth framework (intentional). Future: Entra ID at the reverse proxy / API (Sprint 12 / v1.0).
- Azure access via Entra only; no keys or SAS in code.
- Investigation errors log exception type only; response body is generic 503.
- Frontend holds no cloud credentials. `NEXT_PUBLIC_*` is limited to the API base URL.
- `.env` is gitignored. `.env.example` has empty Azure placeholders.

## Threat notes

| Risk | Mitigation now | Later |
|---|---|---|
| Secret commit | gitignore, public-repo review | secret scanning in CI |
| Demo mistaken for live | provenance in API and UI | workspace policy |
| SSRF via storage account | account name charset check; path prefix `nyc311/` | allowlists |
| Workspace cross-talk | single-process local | Sprint 02 isolation |
| Agent prompt injection | agent not connected | Foundry + action governance |

## Workspace isolation

Not implemented. Catalog is read-only.
