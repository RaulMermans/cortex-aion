# Development

Python 3.11 or 3.12. Node 22. npm 10.

## Native local (default)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
cd apps/web && npm ci && cd ../..
cp -n .env.example .env
python scripts/migrate.py
./scripts/dev.sh
```

- Web: http://127.0.0.1:3000 (redirects to `/w/retailsur/overview` when seeded)
- API: http://127.0.0.1:8000
- Legacy UI: http://127.0.0.1:8000/legacy
- Legacy NYC 311 OS route: http://127.0.0.1:3000/investigations/nyc311
- OpenAPI: http://127.0.0.1:8000/docs
- SQLite: `data/cortex.sqlite` (gitignored)
- Dataset files: `data/dataset-files/` (`CORTEX_DATA_STORAGE_PATH`, gitignored)
- Ontology: `/w/{slug}/data/ontology` (React Flow graph; `@xyflow/react`)
- Intelligence: `/w/{slug}/intelligence` (published metrics; SVG charts, no extra chart library)
- Entities: `/w/{slug}/customers` (published business objects; record URLs under `{entitySlug}/{identity}`)
- Pipelines: `/w/{slug}/data/pipelines`
- Data Quality: `/w/{slug}/data/quality`
- Investigations: `/w/{slug}/investigations`
- Aion Agent: `/w/{slug}/agent` (offline by default; optional live handshake in [Foundry handoff](integrations/FOUNDRY_AGENT_HANDOFF.md))
- Approvals: `/w/{slug}/approvals`
- Governance: `/w/{slug}/automations`
- Settings customization: `/w/{slug}/settings`
- Integration Hub: `/w/{slug}/data/connections`
- Templates: `GET /api/v1/templates`
- Public demonstration: `CORTEX_PUBLIC_DEMO=1`. Uses its own temporary folder and refuses to start next to private settings
- Optional labelled harness: `CORTEX_AGENT_HARNESS=1` (never a Foundry fallback; a deployed environment refuses to start with it)
- Optional Foundry tools: `CORTEX_FOUNDRY_TOOLS_ENABLED=1` after portal registration (see Foundry handoff)

Separate processes:

```bash
CORTEX_MODE=demo python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
cd apps/web && npm run dev
```

## Tests

```bash
python -m pytest -q
cd apps/web && npm run lint && npm run typecheck && npm run build
cd apps/web && npm run test:e2e
npm run test:e2e:demo   # public demonstration, own ports 3100 and 8100
```

Playwright needs both servers; `playwright.config.ts` starts them when missing.

## Docker Compose (optional)

`compose.yaml` runs API + web with a named volume for SQLite. No Postgres/Redis. Not required.

```bash
docker compose up --build
```

## Azure mode

See `docs/v0.2-application.md`. Requires `az login` and exact blob paths. Failures return HTTP 503.

## Versions

Lockfiles: `apps/web/package-lock.json`. Python pins: `requirements-app.txt`.
