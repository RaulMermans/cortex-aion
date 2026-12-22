# Sprint 12 — Release Engineering & Integration Readiness

> Split on 2026-12-22 into 12A (security, persistence, reliability), 12B (enterprise integration), 12C (executive intelligence and agentic experience) and 12D (public demo and final release). The text below is the original specification, kept for history. The public demo stages now belong to 12D. See `SPRINT_12A_SECURITY_RELIABILITY.md`.

## Objective

Harden toward a recruiter-accessible HTTPS demonstration: persistent cloud state, authentication and authorization, security review, CI/CD completion, cost controls and an isolated synthetic public demo. Separate documented preparation from verified deployment. Do not claim production readiness because a private container is already running.

## Scope

Release notes, security review, contract freeze, CI completeness, integration runbooks (still local-first).

**Public Azure demo — distinguish three stages:**

1. **Deployment preparation** (this sprint): architecture notes, checklists, restricted synthetic workspace design, rate-limit intent.
2. **Actual deployment**: provision and publish a recruiter-accessible HTTPS URL. Conditional on Azure eligibility, credits, authorization and security readiness. Not executed in Sprint 09A.
3. **Verification of a publicly accessible URL**: confirm browser access without an Azure account, synthetic-only data, server-side Foundry credentials, no unrestricted admin or tool dispatch on the public surface.

The target is an actually deployed demonstration, not only documentation. Do not provision Azure or publish the app during Sprint 09A.

## Dependencies

Sprints 01–11.

## Tasks

Gap analysis vs DoD; secret scanning; API versioning review; Foundry/Azure handshake docs without implementing cloud deploy.

Document the public demo vs private enterprise split: public demo serves synthetic/historical fixtures only; enterprise workspaces stay private.

## Deliverables

v0.9 checklist, evidence pack, public-demo architecture notes.

## Acceptance

Documented integration steps for Track A/B; documented public demo requirements. No claim of v1.0 cloud validation unless executed.

## Exclusions

Production deployment, billing, changing repo visibility, provisioning Azure in this sprint.
