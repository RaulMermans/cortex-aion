# Scratchpad

## Current sprint
Sprint 10 — Agent Actions & Governance; **offline complete**. Live Azure / Foundry execution remains operator-side. Sprint 11A not started.

## Decisions
- Closed action registry; no general function, SQL or HTTP runner.
- Approval binds to payload hash + revision. External execute is globally denied.
- One local execute path: investigation follow-up after approval.
- Agent proposals are `agent_event` only with a persisted execution event; otherwise `agent_context`.
- `CORTEX_LIVE_INTEGRATIONS` stays off. No production-execution flag.

## Remaining
- Operator: Azure IAM + env bindings + `CORTEX_LIVE_INTEGRATIONS=1`, then verify one Databricks/ADLS/ADF/UC read in the app.
- Operator: Foundry portal tools and live tool-backed turn (Sprint 09B leftover).
- Frontend OAuth denial, persistent storage, public demo (Sprint 12).
- Sprint 11A customization — not started.

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Live Azure data verification remains operator-side.
