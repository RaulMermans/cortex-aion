# Scratchpad

## Current sprint
Sprint 09C — Integration Control Plane; **offline complete**. Live Azure reads pending operator configuration. Sprint 10 not started.

## Decisions
- Operator bindings vs workspace connections vs Azure IAM stay separate. No secrets or arbitrary URLs in the registry.
- `CORTEX_LIVE_INTEGRATIONS` defaults off. Offline processes never start SQL warehouses.
- Synthetic fixtures are labelled and never silently substitute for Azure.
- Existing agent tool names are unchanged; agent access is an explicit connection flag.
- ADF observations are exposed on the connection, not by rewriting `list_runs` length contracts.

## Remaining
- Operator: Azure IAM + env bindings + `CORTEX_LIVE_INTEGRATIONS=1`, then verify one Databricks/ADLS/ADF/UC read in the app.
- Operator: Foundry portal tools and live tool-backed turn (Sprint 09B leftover).
- Frontend OAuth denial, persistent storage, public demo (Sprint 12).
- Sprint 10: action proposals and Approval Center — not started.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Live Azure data verification remains operator-side.
