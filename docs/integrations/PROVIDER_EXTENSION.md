# Provider extension contract

Cortex Aion does not load third-party connector code. New data or agent providers are added by implementing the existing application contracts and registering an operator binding.

This document describes the current extension points. It is not a plugin marketplace.

## Ownership

| Concern | Owner |
|---|---|
| Provider registration and capability declarations | Application (`app/integrations/`, `app/providers/`) |
| Credentials, managed identity, network | Operator / Azure |
| Workspace association and authorization | Application membership and connection records |
| Query execution against enterprise stores | Azure adapters, gated by `CORTEX_LIVE_INTEGRATIONS` |
| Agent inference and tool orchestration | Microsoft Foundry |

## Registration

1. Add a provider type to the integration catalog already used by the control plane.
2. Implement the existing adapter interface: verify, discover, inspect, preview, semantic query or operations observe — only the operations the provider actually supports.
3. Register an operator-owned binding id. Workspace users select that binding; they cannot submit hosts, URLs, connection strings or secrets.
4. Declare supported capabilities on the binding and connection. Unknown capabilities are rejected.

Current implemented provider types: `foundry` (agent status), `databricks_sql`, `unity_catalog`, `adls_gen2`, `azure_data_factory`, `delta_gold`, `local`, `synthetic`.

A semantic query returns either bounded `records`, which the semantic engine aggregates, or a `total` with `groups` computed by the provider. Both must include the observation time, and the source version and data dates when known.

Do not add MongoDB, Snowflake, Google Cloud or other SDKs unless a later sprint implements and verifies them.

## Capability declarations

Capabilities are a closed set used by connections and agent tools, for example `verify`, `discover`, `inspect`, `preview`, `semantic_query`, `operations_observe`. A workspace dashboard or template cannot grant a capability the binding does not declare.

## Connection configuration

Workspace connections store:

- provider type
- operator binding id
- display name
- enabled flag
- authorized resource prefixes
- agent-access flag
- last observed verification status and time

Secrets stay in backend environment variables. The Integration Hub never returns credential values.

## Authentication boundaries

- Local development uses process-configured identity (`CORTEX_LOCAL_IDENTITY_ID`). This is not production IAM.
- Live Azure calls use the operator identity (`AzureCliCredential` or managed identity) only when `CORTEX_LIVE_INTEGRATIONS=1`.
- The frontend never receives cloud credentials.

## Verification

Status changes only after an adapter observation:

| Hub status | Meaning |
|---|---|
| `not_configured` | No usable binding or connection |
| `registered_unverified` | Connection exists; verification has not succeeded |
| `connected_verified` | At least one enabled connection is operational |
| `degraded` | Mixed or partial operational observation |
| `unavailable` | Verification failed or the provider cannot be reached |
| `disabled` | Connections exist but are disabled |
| `unsupported` | Provider type is not implemented |

Configuration persistence is not connectivity.

## Resource discovery and reads

Discovery stays inside authorized prefixes. Reads are bounded. Arbitrary SQL, unrestricted HTTP and user-supplied endpoints are rejected. Synthetic fixtures remain labelled and never substitute for Azure.

## Error handling

Adapters raise explicit failures: unauthorized, not found, timeout, compute unavailable, live integrations disabled. The application does not silently fall back from live to demo.

## Provenance

Every served record, metric or operational observation must carry provenance (`synthetic_demo`, `historical_documented`, `locally_observed`, `live_azure`, and related kinds already used by the product). Hub and dashboard surfaces must not invent health or pipeline activity.

## Workspace isolation

Connection, asset, dataset and dashboard identifiers are workspace-scoped. Cross-workspace ids return 404. Membership is required for every customization and integration read.

## Audit

Connection verification, disablement, discovery and governance decisions write audit events without secrets. Customization cannot disable audit or approval requirements.

## What not to build

- Dynamic code loading
- Third-party connector marketplace
- User-authored executable configuration
- Automatic cloud provisioning from a template
