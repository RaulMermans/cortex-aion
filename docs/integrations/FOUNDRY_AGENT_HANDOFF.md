# Microsoft Foundry agent handoff (Sprint 09B)

Application capabilities exist in Cortex Aion. The production agent is created in the operator's Azure subscription, not in this repository.

## Available to the real agent

- Workspace overview and provider readiness.
- Published semantic context (pinned ontology revision).
- Metric catalog and semantic query.
- Entity search, record fetch, related-record navigation.
- Dataset inspection (metadata, not raw dumps).
- Data quality and operations overviews.
- Bounded investigation context and evidence lists.

Tool names and schemas: `GET /api/v1/workspaces/{id}/agent/tools`.

## Authorization

- Workspace membership is required.
- Module enablement is enforced per tool.
- Conversation history is owner-private.
- Tool arguments cannot select another workspace or identity.
- Authority is derived from the authenticated application request, never from model-supplied IDs.

## Context contract

`POST /api/v1/workspaces/{id}/agent/context/resolve`

Returns workspace, semantic and resource blocks plus `control` (trusted) and `untrusted` (labels, notes). Historical investigation evidence is not replaced with live observations.

## Turn and event contract

`POST .../agent/conversations/{id}/turns` stores the user message, assembles context, and records lifecycle:

`created` → `awaiting_provider` → `processing` | `unavailable` | `failed` | `completed`

Observable events include context prepared, provider request, tool requested/started/completed, evidence retrieved, assistant response, provider unavailable, execution failed.

Streaming is not finalized until Foundry's native event model is known.

## Unresolved Foundry decisions (09B)

- Project endpoint and agent identity.
- Authentication (Entra / managed identity / Foundry-native).
- Invocation API and conversation-state mapping.
- Tool registration (MCP, OpenAPI actions, or callbacks).
- Tool callback authentication.
- Supported response events and citation format.
- Evaluation and consumption limits.

A stored project label is not connectivity.

## 09B acceptance scenarios

1. Horizon: query Total booking records through the connected agent; citation resolves to the published metric and revision; value comes from the Intelligence service.
2. RetailSur: retrieve the coverage investigation context and historical evidence; missing coverage is not interpreted as zero sales.
3. RetailSur: querying an unpublished or unavailable metric returns that state; Horizon data is not substituted.
4. Unconfigured or failed Foundry: user message stored; no fabricated assistant answer.
5. Cross-workspace tool arguments are rejected.
