# Sprint 09 — Aion Agent Experience

Split into 09A (this repository, Track C) and 09B (Microsoft Foundry connection).

## 09A — Application foundation (this sprint)

Conversation UX, persistence, workspace-aware context assembly, read-only business tool registry, evidence citations, execution timeline, provider-neutral integration boundary, and a minimal labelled development harness.

Microsoft Foundry remains not configured. The application must not generate fake assistant answers when Foundry is unavailable. The harness is disabled by default (`CORTEX_AGENT_HARNESS`) and is not a fallback.

## 09B — Real Foundry business tool integration

Native function-call continuation, bounded workspace context, authorized tool dispatch, evidence citations, execution budgets and Agent UX refinement. Streaming is not claimed. Live acceptance requires an operator-verified tool-backed turn.

Handoff: `docs/integrations/FOUNDRY_AGENT_HANDOFF.md`. Completion: `docs/sprints/SPRINT_09B_COMPLETION_REPORT.md`.

## Dependencies

Sprint 08 evidence model; `AgentProvider` from Sprint 01.

## Exclusions

Local LLM inference, LangChain/LangGraph, RAG, write tools, approvals, public deployment, Azure provisioning.
