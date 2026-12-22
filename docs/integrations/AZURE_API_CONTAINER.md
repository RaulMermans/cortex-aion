# Azure API container preparation

The operator has provisioned a Consumption Container Apps environment and a scale-to-zero Microsoft quickstart app in Azure. The existing named Foundry agent has also passed an operator-run SDK smoke test. These are separate checks; the Cortex API itself is not deployed.

## Build and validate
```bash
docker build -f Dockerfile.api -t cortex-aion-api:dev .
docker run --rm -p 127.0.0.1:8000:8000 cortex-aion-api:dev
```
In another terminal: `curl --fail http://127.0.0.1:8000/api/v1/health`.

The image runs as a non-root user and copies only application code, migrations and dependencies. It starts with synthetic/demo data and Foundry disabled. No original data, local database, credentials, Azure resource identifiers or notebooks are included by the Dockerfile. By default SQLite and uploaded files are ephemeral. Do not mount SQLite on Azure Files: the image refuses to start on a network filesystem. Durable state is described in `PERSISTENCE_RECOVERY.md`.

## Publish (not deploy)
On main, use Actions > api-container > Run workflow. The smoke check must succeed before the publish job runs. It publishes an immutable-by-convention commit-SHA tag to GHCR using the workflow token. Package visibility defaults and permissions must be reviewed before Azure pulls the image. No Azure credentials are used and the workflow never changes Azure resources. PRs build and test only.

## Deployment gate (not yet implemented)
Do not replace the publicly reachable quickstart image with this API until:
- Inbound Entra authentication denies anonymous calls and the allowed principals/roles are verified. Tenant membership alone is not sufficient. Current local identity is not a production identity boundary.
- The API can authenticate outbound to Foundry with a scoped managed identity, and a live request is validated.
- Persistence, CPU/memory, ingress target port 8000, and cost controls are reviewed; use demo-only data until authorized live connectors exist.
- A least-privilege OIDC deployment workflow and rollback procedure are reviewed.
- Foundry's OpenAPI registration is limited to authorized tool routes, not the full application API.

This is container build and release preparation only, not a production-ready public deployment or completed Sprint 09B.
