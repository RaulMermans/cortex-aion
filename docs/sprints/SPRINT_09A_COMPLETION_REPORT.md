# Sprint 09A completion report

Aion Agent application foundation. Sprint 09 remains **partially complete** until Sprint 09B connects Microsoft Foundry.

## Baseline and repository state

- Remote `main` at start: `cd27a2e` (Sprint 08 merge `11be0e7` plus subsequent DocumentDB work).
- Latest local migration before this sprint: `0007_investigations`.
- This sprint: migration `0008_agent_conversations`.
- Branch: `cursor/feat-sprint-09a-agent-foundation-d0a3`.

## Sprint 08 corrections

- Contextual metrics resolve `name` (not `metric_name`) and require an explicit metric identity. Missing or ambiguous identities error; the first available metric is never substituted.
- Related-record evidence passes the requested ontology revision and relationship direction.
- Truncated series, columns, properties, contract results and related identities include `truncated`, original count, capture limit and a sample-vs-complete explanation.
- Investigation agent context is bounded (8 items per collection) with included/total/truncated counts and `additional_evidence_path`.

## Conversation architecture

Application SQLite records: conversation, message, turn, execution event. Owner-private. Foundry runtime state is not assumed. Unavailable Foundry stores the user message, marks the turn `unavailable`, and does not invent an assistant reply.

## Context assembly

`POST .../agent/context/resolve` authorizes the workspace, resolves published semantics and optional resource references, and separates `control` from `untrusted` content.

## Business tools

Read-only dispatch over existing services: overview, semantic context, metrics, query, entity search/record/related, dataset inspect, quality, operations overview, investigation context and evidence. Unknown tools and cross-workspace IDs are rejected.

## Provider boundary

`UnavailableFoundryProvider` remains default. `CORTEX_AGENT_HARNESS=1` enables an explicit labelled demonstration. It is not a fallback.

## Verification (local)

| Check | Result |
|---|---|
| `python -m pytest -q` | 82 passed |
| Playwright | 29 passed |
| lint, typecheck, production build | passed |
| Alembic upgrade through `0008_agent_conversations` | exercised by tests and e2e |

Evidence: `evidence/sprint-09a/` (pytest/e2e/build logs and three UI screenshots).

## Security

Workspace isolation, conversation ownership, server-side context, sanitized events. Local identity is not production authentication.

## Known limitations

- Microsoft Foundry is not connected.
- No streaming protocol.
- No write tools or approvals (Sprint 10).
- Harness is development-only.

## Definition of Done

09A application criteria are met locally. Sprint 09 is not fully complete. Sprint 09B must verify the live agent.
