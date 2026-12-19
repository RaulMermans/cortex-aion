# ADR-016: Application-owned action governance

- Status: Accepted
- Date: 2026-12-19
- Relates to: ADR-001, ADR-005, ADR-006, ADR-013, ADR-014, ADR-015

## Context

Sprint 10 must let users propose, review and decide on business actions without turning Cortex Aion into an orchestrator or agent runtime. Azure and Foundry remain responsible for pipelines, models and agent reasoning.

## Decision

1. **Closed action registry.** Representative types only: local investigation follow-up, external pipeline rerun request, and an explicit unsupported mutation type. No general function runner.
2. **Persistent proposals.** Workspace-scoped records hold payload, origin, policy snapshot, validation outcome and lifecycle status. Approval binds to payload hash and revision.
3. **Deterministic policy.** Deny-by-default evaluator for enablement, capabilities, connections and a global ban on external execution. Not a policy language or IAM replacement.
4. **Honest dry-run.** Local schema and object checks. Azure-side verification is labelled `external_verification_required` and is never fabricated.
5. **Local execute is exceptional.** Only the investigation follow-up may persist an application record after approval. Pipeline rerun cannot execute from this app.
6. **Agent origin is structured.** `agent_event` requires a persisted execution event. Otherwise proposals from chat are `agent_context` and remain user-created. There is no agent approve tool.

## Alternatives

- Auto-execute after Foundry function calls — rejected (governance, not autonomy).
- Client-trusted approval flags — rejected (bypass).
- Workflow engine / generic policy DSL — rejected (out of scope).

## Consequences

Migration `0011` stores proposals and governance audit. Live Azure execution remains operator-side and out of Sprint 10. Full OS visual redesign remains Sprint 11B.
