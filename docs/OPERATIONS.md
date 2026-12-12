# Operations (local)

## Health

- `GET /api/v1/health` → `{ "status": "ok" }`
- `GET /api/v1/system/status` → mode, providers
- Web overview and Settings pages consume health/status plus `/api/v1/workspaces`
- Application database: `data/cortex.sqlite` (run `python scripts/migrate.py` if missing)

## Troubleshooting

| Symptom | Check |
|---|---|
| Web shows backend unavailable | API on :8000; `API_INTERNAL_URL` / `NEXT_PUBLIC_API_BASE_URL` |
| Investigation 503 in demo | `CORTEX_MODE` not `demo` or `azure`; domain validation error |
| Azure 503 | `az login`, account name, exact `nyc311/*.parquet` paths, role |
| Ports busy | `CORTEX_API_PORT`, Next.js `-p` |
| Tests import app | run pytest from repository root |

## Logging

Python `logging` at `LOG_LEVEL`. Investigation failures log `type(exc).__name__` only.

## Data Operations

- `GET /api/v1/workspaces/{id}/operations/overview|pipelines|quality|lineage|freshness|alerts|providers|context`
- Evidence is evaluated on request. There is no background monitor, mailer or Slack notifier.
- Pipeline execution, retry and cancel are out of scope.

## Non-goals

No production runbooks, no AKS, no deployment.
