# Sprint 10 — Agent Actions & Governance

## Objective

Proposed actions, Approval Center, deny-by-default policies, dry-run, validation and audit trails. No unrestricted autonomous Azure actions. Read-only tools remain Sprint 09B.

## Scope

Action proposals, approval queue, audit log in application state.

## Dependencies

Sprint 09.

## Tasks

- Typed Action Registry (`investigation.follow_up`, `pipeline.rerun_request`, unsupported mutation).
- Persistent proposals and server-enforced lifecycle.
- Deterministic policy evaluator (deny-by-default, workspace allowlist, capabilities, global external-execution ban).
- Approval Center and Governance overview modules.
- Dry-run / preflight with honest outcomes.
- Governance audit aligned with Sprint 09C connection audit.
- Contextual proposal entry from investigations, pipelines and agent context.

## Deliverables

Governance UI, tests, ADR-016, evidence under `evidence/sprint-10/`.

## Acceptance

No action executes against Azure from the app in this sprint. Approval of a pipeline rerun records a decision only. Local follow-up execution is an application record after explicit approval.

## Exclusions

Workflow engines, unbounded automations, Foundry write tools, Azure provisioning, OS-wide redesign (Sprint 11B).
