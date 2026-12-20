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

## Owner-only Azure frontend release

`.github/workflows/web-container.yml` builds and runs the existing offline gateway/API smoke tests on relevant PRs. When the `ci` workflow succeeds for a same-repository push to current `main`, the existing `AZURE_CD_ENABLED=true` setting opts in to automatic web publication and deployment. Manual dispatch from main publishes after successful CI; select `deploy=true` to deploy as well.

- Configuration: reuse `AZURE_RESOURCE_GROUP`, `AZURE_CONTAINER_APP` (the internal API app, ending in `-api`) and the existing Azure OIDC secrets. The web deployment target is the sibling name ending in `-web`, in the same Container Apps environment. The OIDC principal needs read access to the API app and read/update access on the web app, including permission to read its auth configuration. No Azure credentials are used by PR smoke jobs.
- Release: build the standalone web with the internal API hostname, publish the commit tag to GHCR, and deploy its digest. Stale main commits and unsuccessful CI cannot deploy. Web deployments serialize independently of API deployments.
- Preflight: require internal API ingress, external HTTPS-only web ingress, port 3000, latest revision traffic, owner/public-origin gateway settings and GitHub Easy Auth with anonymous access denied. Only the image is updated; no ingress, secrets, identity or scaling changes are made.
- Verification: inspect the deployment job summary for the previous digest, requested ready revision and anonymous denial of the health route. The operator must still sign in and verify the actual UI and API. A protected anonymous response does not prove authenticated connectivity.
- Rollback: if the new revision is unhealthy or breaks the owner UI, the operator can deploy the previously recorded web image digest to the same web app via Azure. Coordinate rollback with any concurrent release and verify auth and UI again. Failed readiness checks report failure rather than automatically changing traffic or auth settings.
- Both automatic releases can be disabled using the shared CD opt-in variable. The web workflow does not provision resources, broaden access or publish a public demo.

## Non-goals

No production multi-tenant deployment, no AKS, no public enterprise demo.
