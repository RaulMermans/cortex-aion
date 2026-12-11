# Development

Python 3.11 or 3.12. Node 22. npm 10.

## Native local (default)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
cd apps/web && npm ci && cd ../..
cp -n .env.example .env
./scripts/dev.sh
```

- Web: http://127.0.0.1:3000
- API: http://127.0.0.1:8000
- Legacy UI: http://127.0.0.1:8000/legacy
- OpenAPI: http://127.0.0.1:8000/docs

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
```

Playwright needs both servers; `playwright.config.ts` starts them when missing.

## Docker Compose (optional)

`compose.yaml` runs API + web only. No databases. Not required.

```bash
docker compose up --build
```

## Azure mode

See `docs/v0.2-application.md`. Requires `az login` and exact blob paths. Failures return HTTP 503.

## Versions

Lockfiles: `apps/web/package-lock.json`. Python pins: `requirements-app.txt`.
