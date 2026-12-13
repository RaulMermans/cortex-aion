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


## 09B first handshake — existing prompt agent

The application can opt in to an existing named prompt agent using the Azure AI Projects 2.x SDK. The agent remains authored in the Foundry portal; the application does not create, publish, overwrite or deploy it. Follow the [Microsoft prompt agent quickstart](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/prompt-agent).

1. Install requirements-app.txt; authenticate using Azure CLI on the development machine.
2. Copy the project endpoint from Foundry's Home page. Set the following in the backend process environment (do not commit actual values):
   ```bash
   export CORTEX_FOUNDRY_ENABLED=1
   export CORTEX_AUTH=cli
   export FOUNDRY_PROJECT_ENDPOINT='https://<resource>.services.ai.azure.com/api/projects/<project>'
   export FOUNDRY_AGENT_NAME='<existing-agent-name>'
   ./scripts/dev.sh
   ```
3. Open the Agent workspace and send a short non-sensitive message. Inspect the response and execution timeline; send a follow-up to verify native conversation reuse.
4. Disable by unsetting CORTEX_FOUNDRY_ENABLED. No local or simulated fallback is automatic.

This first bridge sends only user messages; **no business context or tools are sent yet**. Use synthetic/non-sensitive prompts. Foundry conversations persist remotely; local archival does not delete remote conversations. The current local identity is not suitable for public hosting. A successful turn records an observed connection, not an ongoing health probe. The latest named agent version is resolved by the SDK; version pinning, drift control and CI/CD remain separate tasks. No Azure resource or billable inference is created by CI. Real invocation consumes model tokens. Live acceptance from the application is still pending.
