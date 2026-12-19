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
