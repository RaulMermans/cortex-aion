# ADR-014: Microsoft Foundry agent ownership, application context, conversations and business tools

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-001, ADR-003, ADR-006, ADR-007, ADR-013

## Context

Sprint 09A must prepare Cortex Aion for a production Aion Agent authored in Microsoft Foundry. The application already owns workspace context, semantic analytics, entities, operations and investigations. A second reasoning runtime would duplicate Track B and be discarded at integration time.

## Decision

1. **Foundry owns reasoning.** Model selection, planning, tool choice and native conversation runtime remain Track B. Cortex Aion does not host an LLM, orchestrator, RAG store or planning loop.
2. **The application owns UX, persistence and tools.** Conversations, messages, turns and observable execution events are application state in SQLite. They are private to the creating identity. Foundry runtime state is mapped later; no assumed thread model.
3. **Context is assembled server-side.** The UI sends stable resource references. The API authorizes the workspace, resolves published revisions and returns bounded semantic and resource context. User notes, ontology descriptions and investigation text stay untrusted and separate from control metadata.
4. **Business tools are read-only dispatch over existing services.** The registry names operations Foundry may later request. Arguments cannot grant extra authority. Unknown tools are rejected. Mutations wait for Sprint 10.
5. **Unavailability is explicit.** `UnavailableFoundryProvider` remains the default. A development harness may emit labelled demonstration events only when explicitly enabled and selected. It is never a silent fallback.

## Alternatives

- Simulated chat as the default UX — rejected (misrepresents Foundry).
- MCP/OpenAPI tool publishing in 09A — rejected (transport is a 09B decision).
- Shared workspace conversation history — rejected (ownership boundary).

## Consequences

The Agent module can be used as an application foundation while `agent.foundry` stays unavailable. Sprint 09B connects the real agent with a gated native function-call loop; conversations, context assembly and tool implementations remain application-owned.
