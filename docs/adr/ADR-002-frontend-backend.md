# ADR-002: Frontend and backend architecture

- Status: Accepted
- Date: 2026-12-11

## Context

v0.2 is a FastAPI app serving one HTML file. Sprint 01 needs a durable OS shell without breaking the investigation API.

## Decision

- Backend remains the `app/` FastAPI package (compatibility). Platform routes under `/api/v1`.
- Frontend is Next.js (App Router) + TypeScript strict + Tailwind in `apps/web`.
- Legacy `index.html` stays at `GET /legacy`.
- No new database for Sprint 01.

## Alternatives

- Split `apps/api` immediately — deferred; extra migration risk.
- SPA on FastAPI static files — rejected; poor long-term UX architecture.
- Full rewrite of investigation domain — rejected.

## Consequences

Two processes locally. Next proxies or calls the API base URL. Import paths for tests stay `app.*`.
