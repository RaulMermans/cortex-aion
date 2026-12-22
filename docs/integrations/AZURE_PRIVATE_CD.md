# Private Azure API delivery

Operator validation on 2026-12-14: the API container was healthy in Azure, /api/v1/health reported v0.8.0, and a live application agent turn completed against Foundry using the system-assigned managed identity. Ingress is internal; the demo app is configured for 0–1 replicas. Storage remains ephemeral. This does not establish a public user authentication boundary or full tool/data connectivity.

## GitHub OIDC deployment (initially opt-in)
The separate user-assigned deployment identity trusts only the main branch via its federated credential. Grant Container Apps Contributor scoped to the existing API Container App, not to the subscription. This built-in role grants management of the target resource; it is not image-update-only. Keep main protected and review changes to workflows before merging.

In Settings > Secrets and variables > Actions, set repository secrets AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID from the deployment identity and subscription. Set repository variables AZURE_RESOURCE_GROUP and AZURE_CONTAINER_APP to the existing target. Do not commit environment-specific identifiers or credentials.

Run api-container on main with the deploy input checked. A successful main CI for that exact SHA is required. PR builds cannot publish or deploy. A manual run without the deploy input only publishes. The workflow pins the published image digest, checks that the target ingress is internal on port 8000, changes only the image, and checks Azure revision readiness. This is a control-plane check, not an internal HTTP or live agent test; perform those separately from inside the container. Scale-to-zero can affect readiness observation. No automatic rollback is attempted.

After the first successful deployment and operator verification, set repository variable AZURE_CD_ENABLED=true to enable deployment after successful main push CI. Unset it or set false to stop automatic CD. Stale main commits are refused. Do not enable automatic CD before verifying the first deployment.

The main CI now includes the secret and dependency scans, and both workflows require that CI before they publish. An advisory that does not apply is excepted by name in `.github/workflows/security.yml` through review.

For rollback, record the previous image in the job summary and use az containerapp update -g <resource-group> -n <container-app> --image <previous-image> after checking that ingress remains internal. Revisions and image rollback do not restore application data, and never undo a migration: an image older than the database schema refuses to start. Take a backup before a release that adds a migration (`PERSISTENCE_RECOVERY.md`).

Public access, persistent storage, application identity/authorization, Foundry tool execution and business data connectors remain separate gates.
