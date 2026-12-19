# Sprint 10 completion report

Software implementation is **complete for offline governance**. Azure execution is **blocked by design**. Live Foundry/Azure acceptance is unchanged from Sprint 09C and remains operator-side.

## Baseline

- Remote `main` at start: `62c4646` (PR #29, Sprint 09C).
- Branch: `cursor/feat-sprint-10-governance-3d15`.
- Application version: `0.8.4`.
- Migration `0011_governance`: `action_proposals`, `governance_audit_events`.

## Implemented

- Typed Action Registry: `investigation.follow_up` (local), `pipeline.rerun_request` (external, dry-run only), `azure.unrestricted_mutate` (unsupported).
- Persistent workspace-scoped proposals with origin resolution, payload hash, revision and lifecycle: draft, pending approval, approved, rejected, cancelled, blocked.
- Deterministic deny-by-default policy (workspace allowlist, capabilities/connections, global external-execution ban).
- Preflight/dry-run outcomes: `validated_local`, `external_verification_required`, `blocked`, `unsupported`.
- Approval integrity: hash + revision must match; duplicate decisions rejected; payload edits require re-validation.
- One local execute path: approved investigation follow-up via existing investigation services. Pipeline rerun never executes.
- Approval Center (`/w/{slug}/approvals`) and Governance overview (`/w/{slug}/automations`).
- Contextual proposal entry from investigations, pipelines and agent conversation context (`agent_context` unless a persisted execution event exists).
- Governance audit consistent with Sprint 09C (no secrets).
- Horizon seed: pending + rejected follow-up journey. RetailSur seed: blocked ADF rerun without a live connection.

## Architecture

See ADR-016. Cortex Aion owns proposals, policy, approvals and UX. Azure/Foundry own pipelines, models and agent reasoning. No second runtime, ETL engine or production-execution flag.

## Authorization limitations

Local identity remains process-configured (`CORTEX_LOCAL_IDENTITY_ID`). Workspace membership and roles are enforced, but this is not production-grade multi-user IAM. The agent has no approve tool.

## Tests (local)

| Check | Result |
|---|---|
| `python -m pytest -q` | 109 passed |
| Playwright | 33 passed (including 2 Sprint 10 journeys) |
| lint, typecheck, production build | passed |

Evidence: `evidence/sprint-10/ui-approvals-before.png`, `ui-horizon-approval.png`, `ui-governance-overview.png`, `ui-retailsur-blocked.png`.

CI must not set a flag that enables Azure mutation. None was added.

## Operator handoff

No new Azure resources, identities or Foundry agent versions are required for Sprint 10. Future live pipeline execution would need operator-owned ADF connectivity and a later product decision; this sprint does not start jobs.

## Known limitations

- External actions cannot execute.
- Dry-run does not call Azure.
- Full OS visual redesign remains Sprint 11B. Sprint 10 tightened Approval Center, Governance, pipelines/quality headers and reduced shell badge noise.
- Live Foundry tool-backed turns remain pending operator verification.

## Sprint 11A

Not started.
