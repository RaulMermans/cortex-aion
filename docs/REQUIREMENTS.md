# Requirements

## Functional — Sprint 02 (current)

- Local FastAPI service with health, readiness-style system status, capability listing and NYC 311 investigation.
- Preserve `GET /api/investigation` and the legacy HTML workspace.
- Next.js OS shell with real routes for all named nav items.
- Functional screens: Overview, NYC 311 investigation, Settings/system status.
- Remaining nav targets show labelled empty states (planned / not operational).
- Persistent workspaces: create, update, archive, restore, module configuration, preferred workspace.
- Seeded RetailSur (primary) and Horizon Hospitality (synthetic). NYC 311 is not a default workspace.
- DataProvider and AgentProvider contracts; demo data provider; Foundry provider reports unavailable.
- No silent live→demo fallback.

## Functional — later

See sprint specifications 02–12. Do not treat those as current commitments in the UI.

## Non-functional

- Default path: no Azure credentials, no paid APIs.
- Typed HTTP contracts (OpenAPI from FastAPI; TypeScript types aligned to responses).
- Public repository: no secrets or unauthorized datasets.
- Desktop-first, responsive, accessible interactive states, light and dark tokens.
- CI: backend tests, frontend lint/typecheck/build, smoke tests; no Azure secrets.
