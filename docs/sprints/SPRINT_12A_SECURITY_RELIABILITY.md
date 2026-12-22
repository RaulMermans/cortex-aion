# Sprint 12A — Security, Persistence & Reliability

## Objective

Make the existing application safe to operate continuously: no lost state, no unsafe configuration, predictable failures and bounded consumption. No new business features and no redesign.

## Scope

Configuration that fails closed, server-side authorization, durable application state, safe migrations, backup and recovery, agent and integration resilience, consumption limits, structured logs, readiness, focused supply-chain checks.

## Dependencies

Sprints 01–11B and the existing Azure delivery workflows.

## Acceptance

- Critical findings in scope are resolved and the rest are documented.
- State survives container replacement on a representative local topology.
- A backup is restored and compared.
- Migrations are verified from an empty and from an existing database.
- Provider failures are recorded and never replaced by sample data.
- Existing workflows, screens and tests keep working.

## Exclusions

Azure provisioning or changes, IAM, credential rotation, Foundry agent changes, compute starts, pipeline runs, public ingress, executive dashboards (12C), public demo (12D).

## Records

Findings: `docs/SECURITY_RELIABILITY_ASSESSMENT.md`. Decision: ADR-018. Runbook: `docs/integrations/PERSISTENCE_RECOVERY.md`. Results: `SPRINT_12A_COMPLETION_REPORT.md`.
