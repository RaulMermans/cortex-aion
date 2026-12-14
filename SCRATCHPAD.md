# Scratchpad

## Current sprint
Sprint 09B — Foundry business tools; **integration-ready**. Offline contracts verified. Live tool-backed Foundry acceptance pending operator configuration.

## Decisions
- Existing prompt agent remains portal-authored. No parallel runtime or silent fallback.
- Business tools stay disabled in deployed environments until `CORTEX_FOUNDRY_TOOLS_ENABLED=1`.
- Function results return with the native `call_id`. Foundry continues the turn.
- Harness cannot enable on `container` / `production` environments.
- Direct `/agent/tools/execute` is a local development endpoint only.

## Remaining
- Operator: register `azure/foundry/tools.readonly.json` on the named prompt agent (or set `CORTEX_FOUNDRY_INLINE_TOOLS=1`).
- Verify Horizon `query_metric` (40 booking records) and RetailSur investigation evidence through the live agent.
- Sprint 09C: Databricks / ADLS / Unity Catalog / Data Factory read-only providers.
- Frontend OAuth denial, persistent storage, public demo (Sprint 12).

## Blockers
UAX directory prevents manual Entra application registration. No public ingress or live enterprise data until a verified user authorization boundary exists. Portal tool registration and live Foundry tool verification remain operator-side.
