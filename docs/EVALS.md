# Evaluations

Sprint 01 evaluates the **application**, not an agent.

## Application checks

- Contract tests against OpenAPI-backed responses.
- Playwright smoke: startup, overview, investigation happy path, status, API-down.
- Manual: demo labelling visible; no fake RetailSur KPIs.

## Agent evaluations (Sprint 09B)

Offline CI uses a mocked Responses transport: function-call continuation, authorization, evidence citations, budgets and no simulation fallback. Do not run paid Foundry evaluations in CI.

Operator-invoked live check: `python -m scripts.eval_foundry_agent` after `CORTEX_FOUNDRY_TOOLS_ENABLED=1`. Horizon booking records and RetailSur coverage remain the acceptance prompts. Results are not fabricated when credentials are absent.
