# Scratchpad

## Current sprint
Sprint 11B — Product Design, Enterprise UX & Visual Consolidation; **offline complete**. Live Azure / Foundry execution remains operator-side. Sprint 12 not started.

## Decisions
- Product chrome uses the mark palette (charcoal, silver, `#f84800`). Light theme uses a deeper orange (`#c43200`) for AA contrast on buttons.
- Workspace `accent_color` is an identity chip only. It no longer overrides `--accent`.
- Dark is the default theme so the OS matches the logo on first visit.
- Design tokens live in `apps/web/app/globals.css`. Shared primitives stay in `apps/web/components/ui/`. No second UI framework.

## Remaining
- Operator: Azure IAM + env bindings + `CORTEX_LIVE_INTEGRATIONS=1`, then verify one Databricks/ADLS/ADF/UC read in the app.
- Operator: Foundry portal tools and live tool-backed turn (Sprint 09B leftover).
- Frontend OAuth denial, persistent storage, public demo (Sprint 12).
- Sprint 11B pull request remains open pending explicit merge authorization.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Live Azure data verification remains operator-side.

## Release-engineering handoff — frontend CD
- Scope: operator-requested CI/CD follow-up only; does not complete Sprint 12 or provision Azure resources.
- Frontend CD now follows successful trusted main CI when `AZURE_CD_ENABLED=true`. It uses the existing OIDC credentials, resource group and internal API name; derives the sibling web app by replacing the `-api` suffix with `-web`.
- The deployment preserves ingress/authentication settings and refuses to proceed unless the target is HTTPS-only, uses GitHub Easy Auth and owner-gateway configuration, and routes traffic to the latest revision. It uses a GHCR digest and verifies Azure readiness and anonymous access denial.
- Local verification: workflow YAML parsed and every shell block passed `bash -n`. Full Docker/CI and actual Azure deployment remain to be verified in GitHub Actions after review/merge. The OIDC principal must have permissions on the existing web app (including auth configuration read); if not, grant only the needed web-app scope operator-side.
- Operator has separately observed a live Gold read and successful Foundry tool-backed turn. This is not a public-demo or full security acceptance.
