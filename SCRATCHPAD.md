# Scratchpad

Compact operational handoff. Overwrite in place; do not append a transcript.

## Current sprint

Sprint 09A — Aion Agent Experience & Foundry integration foundation (complete locally; PR pending CI inspection).

## Current task

Handoff. Next implementation is Sprint 09B (real Microsoft Foundry connection), not Sprint 10.

## Decisions

- Foundry owns reasoning (ADR-014). No local LLM or silent simulation fallback.
- Conversations are owner-private application state.
- Read-only tools dispatch to existing services. Mutations are Sprint 10.
- `CORTEX_AGENT_HARNESS` is explicit and labelled.

## Completed

- Sprint 08 evidence corrections.
- Migration `0008_agent_conversations`.
- Agent APIs, tool registry, unavailable Foundry provider, optional harness.
- Global Agent workspace, contextual panel, settings inspector.
- Lean tests: 5 backend scenarios; two Playwright journeys. 82 pytest / 29 e2e locally.

## Remaining

- Remote CI inspection after push.
- Sprint 09B live Foundry connection.

## Blockers

None.

## Next action

Start Sprint 09B only when the real Foundry agent exists. Consume `docs/integrations/FOUNDRY_AGENT_HANDOFF.md`.
