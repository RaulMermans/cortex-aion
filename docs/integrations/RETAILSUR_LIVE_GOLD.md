# RetailSur live Gold — first bounded integration

The operator verified the backend managed identity can GET the Delta log, HEAD a
Parquet file and list the approved prefix; an adjacent table list and root list
returned 403. The deployed reader subsequently opened the actual Delta snapshot
and reached its scan stage, where the PyArrow engine rejected deletionVectors.
Full DataFusion snapshot decoding from Azure remains to be verified.

This change uses delta-rs with an Azure Storage bearer token obtained in memory
from ManagedIdentityCredential. It resolves the latest Delta version for each
request and reads the active snapshot, not a hardcoded filename or a Parquet
glob. Uses the built-in DataFusion scan to honor deletion vectors and column
mapping; PyArrow consumes Arrow batches only. No SQL Warehouse, copies,
persistent credentials or additional role grants.

## Activation (operator only)

Keep the feature off until the actual GitHub OAuth owner boundary has been
verified, including denied anonymous and non-owner sessions and the backend's
internal ingress. The application still uses a server-configured local identity;
this is not a production multi-tenant authorization boundary.

API environment settings:

- CORTEX_AUTH=managed_identity (existing setting)
- CORTEX_RETAILSUR_STORAGE_ACCOUNT (operator supplies existing account name)
- CORTEX_RETAILSUR_LIVE_ENABLED=1 (default off)

Existing ABAC grant must allow reading and listing only
gold/retailsur/delta/facturacion_diaria/. Do not broaden it to make an SDK
probe succeed. If delta-rs requires an out-of-scope operation, diagnose and
adapt the connector first. Direct ADLS access is independently authorized by
Azure; it does not enforce Unity Catalog row masks or filters.

## Acceptance

- CI must pass before merge/deploy. No new Azure infrastructure required.
- With feature disabled: the owner-only GET
  /api/v1/workspaces/{RetailSur workspace ID}/intelligence/live-gold reports not_configured.
- After deployment and security validation, set the API flags above.
- Open Intelligence as the authorized owner and click Refresh live data.
- Verify status ok, Delta version, read timestamp, recorded net revenue, gross
  margin, row count and date range against the actual Gold table.
- With Foundry tools enabled, get_workspace_overview includes a separate
  live_gold block. Verify a tool-backed turn uses that block, not historical
  or synthetic metrics, and explicitly identifies its Delta version.
- On Azure/Delta/schema/budget failure, unavailable is returned without values.
- Disable CORTEX_RETAILSUR_LIVE_ENABLED to roll back. Restore scale to 0–1.

Limits: 64 active files, 32 MiB compressed bytes and 100k rows (or lower process
row limit). Requires row-count statistics and exact numeric financial measures.
These are data-scan limits, not a hard deadline or total metadata/HTTP budget.
Unsupported Delta reader features fail closed. No caching or background polling.
Coverage is not guaranteed by the recorded amounts. Other Gold, Silver and Bronze
tables need their own authorization.

## Published metrics (Sprint 12B)

The same reader now backs the operator binding `binding.retailsur.gold`, which
exists only while the settings above are present and is limited to RetailSur
owners. An owner clicks **Add Gold metrics to the draft** after a successful
refresh, reviews the ontology and publishes it. From then on, Intelligence,
Overview, agent tools and investigations use those metrics, and the separate
`live_gold` block is no longer added to the agent's workspace overview.

The agent can use the published metrics only if agent access was allowed on the
connection. Mapping, coverage rules and limits: `docs/architecture/ENTERPRISE_INTEGRATION.md`.
Live checks: `LIVE_ACCEPTANCE_MATRIX.md`.
