# Operations (local)

## Health

- `GET /api/v1/health` → liveness only. Unchanged; used by the container workflows and Azure.
- `GET /api/v1/health/ready` → `ready`, `degraded` or `not_ready`. Returns 503 only when the database is unavailable or has another schema. Reports storage, durability, configured providers and the last recorded provider outcome. It never calls a provider.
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

One JSON object per line on stderr at `LOG_LEVEL`. Every line of a request shares a `request_id`, also returned as `X-Request-ID`.

Events: `startup`, `startup_failed`, `shutdown`, `request`, `provider_call`, `agent_turn`, `tool_call`, `live_gold_read`, `database_unavailable`. Errors record the exception type and code locations, never its message. Policy decisions stay in the governance audit tables.

## Consumption limits

| Limit | Default | Setting | Scope |
|---|---|---|---|
| Foundry turns per 24 hours | 200 | `CORTEX_AGENT_MAX_TURNS_PER_DAY` | database, all replicas (approximate under concurrency) |
| Concurrent operations, per kind | 2 | `CORTEX_EXPENSIVE_CONCURRENCY` | per process |
| Operations per minute, per kind | 30 | `CORTEX_EXPENSIVE_PER_MINUTE` | per process |
| Tool calls, rounds, seconds, output tokens per turn | see `app/config.py` | `CORTEX_AGENT_MAX_*` | per turn |
| Upload size, rows, columns, preview page, storage | see `.env.example` | `CORTEX_MAX_*` | per request / storage folder |
| JSON request body | 2 MB | fixed | per request |
| Provider response | 4 MB | fixed | per call |
| Provider operation | 4 × the connection's request limit, at most 90 s | connection setting | per operation |

Kinds are agent turns, live provider reads, live Gold reads and uploads. Exceeding a limit returns 429, except live Gold, which reports itself unavailable. Per-process limits multiply by the number of replicas; keep one replica, or move them to the database first. There is no billing data here: set an Azure budget alert separately.

Foundry requests and SQL statements are never retried automatically. Idempotent provider reads are retried once.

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
- An image rollback does not roll back the database. A release older than the schema refuses to start; see `docs/integrations/PERSISTENCE_RECOVERY.md`.
- Rollback: if the new revision is unhealthy or breaks the owner UI, the operator can deploy the previously recorded web image digest to the same web app via Azure. Coordinate rollback with any concurrent release and verify auth and UI again. Failed readiness checks report failure rather than automatically changing traffic or auth settings.
- Both automatic releases can be disabled using the shared CD opt-in variable. The web workflow does not provision resources, broaden access or publish a public demo.

## Non-goals

No production multi-tenant deployment, no AKS, no public access to enterprise data. The public demonstration is a separate synthetic deployment (`docs/integrations/PUBLIC_DEMO_DEPLOYMENT.md`).
