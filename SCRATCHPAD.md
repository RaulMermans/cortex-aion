# Scratchpad

## Current sprint
Sprint 11A — Enterprise Customization, Workspace Templates & Integration Hub; **offline complete**. Live Azure / Foundry execution remains operator-side. Sprint 11B not started.

## Decisions
- Configuration version 2 is normalized on read. Seed and migrations do not overwrite existing workspace configuration.
- Templates fill empty fields only, require confirmation, and never publish ontology or create datasets.
- Mandatory modules: overview, investigations, automations, approvals, settings. Visibility is not authorization.
- Dashboard widgets call existing Intelligence, Operations, Integrations, Investigations and Governance services.
- Integration Hub reports observed connection state. `CORTEX_LIVE_INTEGRATIONS` stays off.
- First ontology bootstrap is concurrency-safe so Overview, dashboard and onboarding can load together.

## Remaining
- Sprint 11A pull request remains open pending explicit merge authorization.
- Operator: Azure IAM + env bindings + `CORTEX_LIVE_INTEGRATIONS=1`, then verify one Databricks/ADLS/ADF/UC read in the app.
- Operator: Foundry portal tools and live tool-backed turn (Sprint 09B leftover).
- Frontend OAuth denial, persistent storage, public demo (Sprint 12).
- Sprint 11B product-wide visual redesign — not started.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Live Azure data verification remains operator-side.
