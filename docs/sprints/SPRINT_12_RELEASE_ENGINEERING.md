# Sprint 12 — Release Engineering & Integration Readiness

## Objective

Harden the local product toward v0.9: evidence, checklists, integration contracts for v1.0 (which remains out of sprint). Plan an Azure-native public demo without implementing it here.

## Scope

Release notes, security review, contract freeze, CI completeness, integration runbooks (still local-first).

**Public Azure demo (planning only in this sprint):**

- Azure-native public demo deployment with a public HTTPS URL that recruiters can open without an Azure account.
- Restricted synthetic demonstration workspace, separate from private enterprise environments.
- Server-side credentials and authorization; agent usage limits where applicable.
- Reproducible deployment documentation. Do not provision Azure or publish the app during Sprint 08.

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
