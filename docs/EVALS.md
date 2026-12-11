# Evaluations

Sprint 01 evaluates the **application**, not an agent.

## Application checks

- Contract tests against OpenAPI-backed responses.
- Playwright smoke: startup, overview, investigation happy path, status, API-down.
- Manual: demo labelling visible; no fake RetailSur KPIs.

## Future agent evaluations (Track B + Sprint 09+)

Foundry-native evaluation for the production Aion Agent. Application-side evals will score: grounded citations to evidence, refusal when providers are unavailable, no invented metrics. Simulated conversation provider is Sprint 09. Do not add LLM-as-judge in this repository until Foundry connectivity exists.
