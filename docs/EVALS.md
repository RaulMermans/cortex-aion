# Evaluations

Sprint 01 evaluates the **application**, not an agent.

## Application checks

- Contract tests against OpenAPI-backed responses.
- Playwright smoke: startup, overview, investigation happy path, status, API-down.
- Manual: demo labelling visible; no fake RetailSur KPIs.

## Future agent evaluations (Track B + Sprint 09B)

Foundry-native evaluation for the production Aion Agent. Application-side checks in 09A cover conversation ownership, context isolation, real tool dispatch and explicit unavailability. Do not add LLM-as-judge until Foundry connectivity exists.
