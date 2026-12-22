# Scratchpad

## Current sprint
Sprint 12D — Release Qualification, Public Demo & Final Delivery; **release-candidate-ready (0.9.0-rc.1), private and public Azure acceptance pending**. Do not merge, tag or release without explicit authorization (main deploys to Azure). No further feature sprint is planned.

## Live acceptance, 22 December 2026
- Gold, ontology, Overview, Intelligence, Aion, evidence and governance were exercised on the private instance: `docs/releases/LIVE_ACCEPTANCE_2026-12-22.md`.
- Six defects are fixed on `fix/live-acceptance-hotfix`, not yet observed live. State is still ephemeral, so each deployment erases the Gold setup.

## Sprint 12D handoff
- Report: `docs/sprints/SPRINT_12D_COMPLETION_REPORT.md`. Gates and findings: `docs/releases/QUALIFICATION_v0.9.0-rc.1.md`.
- The public demonstration is a separate default-deny profile (ADR-019, `app/public_demo.py`, `docs/integrations/PUBLIC_DEMO_DEPLOYMENT.md`). A new API operation stays closed there until it is listed.
- Secret and dependency scans now run inside `ci`, so they block deployment.
- No migration, no new setting for the private instance, no Foundry tool schema change.

## Sprint 12C handoff
- Report: `docs/sprints/SPRINT_12C_COMPLETION_REPORT.md`. Design: `docs/design/EXECUTIVE_EXPERIENCE.md`. Statistics: `docs/STATISTICAL_METHODS.md`.
- `AnalysisService` adds periods, comparisons, statistics and findings on top of `IntelligenceService.query`. Dashboard, Studio, Aion context and reports all use it.
- Horizon gains synthetic daily operations data. An existing workspace is extended only if its ontology was never edited.
- No migration, no new required setting, no Foundry tool schema change.

## Sprint 12B handoff
- Flows and mappings: `docs/architecture/ENTERPRISE_INTEGRATION.md`. Live checks: `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`. Report: `docs/sprints/SPRINT_12B_COMPLETION_REPORT.md`.
- `IntelligenceService.query` is the only way to compute a metric; `app/integrations/access.py` decides whether a connected source may answer.
- Gold rows are daily totals by store and category, never transactions. An owner adds the metrics to the draft and publishes them.
- No migration, no new required setting, no Foundry tool schema change.

## Sprint 12A handoff
- Findings: `docs/SECURITY_RELIABILITY_ASSESSMENT.md`. Report: `docs/sprints/SPRINT_12A_COMPLETION_REPORT.md`. Recovery: `docs/integrations/PERSISTENCE_RECOVERY.md`.
- PostgreSQL plus a mounted dataset folder is the durable topology (ADR-018). SQLite stays the local default and is refused on network filesystems.
- Any `CORTEX_ENV` other than local, development, dev or test counts as deployed. Unsafe settings stop startup: review the pre-merge list in the runbook first.
- Until the operator provisions PostgreSQL, the deployed API still runs on ephemeral SQLite and `/api/v1/health/ready` reports `degraded`.

## Decisions
- Product chrome uses the mark palette (charcoal, silver, `#f84800`). Light theme uses a deeper orange (`#c43200`) for AA contrast on buttons.
- Workspace `accent_color` is an identity chip only. It no longer overrides `--accent`.
- Dark is the default theme so the OS matches the logo on first visit.
- Design tokens live in `apps/web/app/globals.css`. Shared primitives stay in `apps/web/components/ui/`. No second UI framework.

## Remaining
- Operator: Azure IAM + env bindings + `CORTEX_LIVE_INTEGRATIONS=1`, then work through the live acceptance matrix (Sprint 12B).
- Operator: Foundry portal tools and live tool-backed turn (Sprint 09B leftover).
- Operator: provision durable state and run the recovery drill (Sprint 12A handoff). Deploying the public demonstration is a separate operator step.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Live Azure data verification remains operator-side.

## Release-engineering handoff — frontend CD
- Scope: operator-requested CI/CD follow-up only; does not complete Sprint 12 or provision Azure resources.
- Frontend CD now follows successful trusted main CI when `AZURE_CD_ENABLED=true`. It uses the existing OIDC credentials, resource group and internal API name; derives the sibling web app by replacing the `-api` suffix with `-web`.
- The deployment preserves ingress/authentication settings and refuses to proceed unless the target is HTTPS-only, uses GitHub Easy Auth and owner-gateway configuration, and routes traffic to the latest revision. It uses a GHCR digest and verifies Azure readiness and anonymous access denial.
- Local verification: workflow YAML parsed and every shell block passed `bash -n`. Full Docker/CI and actual Azure deployment remain to be verified in GitHub Actions after review/merge. The OIDC principal must have permissions on the existing web app (including auth configuration read); if not, grant only the needed web-app scope operator-side.
- Operator has separately observed a live Gold read and successful Foundry tool-backed turn. This is not a public-demo or full security acceptance.
