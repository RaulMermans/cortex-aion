# Cortex Aion — agent instructions

Canonical operating instructions for every coding agent. Do not duplicate this file.

## Product

Cortex Aion is an Azure-native Agentic Business Operating System. It unifies enterprise data, business intelligence, CRM exploration, data operations, investigations and governed agent interaction in one configurable workspace.

Positioning: **Your entire business. One intelligent operating system.**

RetailSur is the first enterprise implementation and the primary product workspace. NYC 311 is preserved as historical academic work and is not a default workspace. Horizon Hospitality is a synthetic second workspace proving the engine is not coupled to RetailSur.

## System boundaries

Three independent tracks:

| Track | Owner | Role |
|---|---|---|
| A — Azure Data Platform | UAX Big Data programme | ADF, ADLS Gen2, Databricks, PySpark, Delta Lake, Unity Catalog, Bronze/Silver/Gold |
| B — Azure AI Foundry | Microsoft Applied Skills / Foundry | Production Aion Agent, models, tools, knowledge, evaluation |
| C — Product engineering | this repository | Application, contracts, ontology (app-level), UX, tests, DX |

Azure is the data execution engine. Microsoft Foundry is the agent execution engine. Cortex Aion is the application and integration layer.

Do not build a parallel agent runtime, local LLM stack, LangChain/LangGraph orchestration, or a second data platform.

Default development runs locally with **no Azure credentials, cloud provisioning or paid API calls**.

## Required reading (in order)

1. This file.
2. `SCRATCHPAD.md` — current sprint and handoff.
3. `ROADMAP.md` — twelve-sprint map.
4. The active sprint specification under `docs/sprints/`.
5. `docs/ARCHITECTURE.md`, `docs/MOCKED_VS_LIVE.md`, `docs/SECURITY.md`, `docs/DATA_POLICY.md`.
6. Relevant ADRs in `docs/adr/` before changing boundaries.

Update `SCRATCHPAD.md` after each meaningful milestone. Keep documentation aligned with implemented behaviour.

## Repository map

| Path | Authority |
|---|---|
| `app/` | FastAPI application (v0.2 compatibility layer; platform, workspaces, Data Hub, ontology, intelligence, entities, operations, investigations, agent foundation) |
| `fixtures/synthetic/` | Notes for generated Horizon fixtures (generator in `app/datasets/horizon.py`) |
| `apps/web/` | Next.js OS frontend |
| `azure/` | Track A artifacts (ADF JSON, Databricks notebooks) — do not rewrite for product UX |
| `docs/` | Product, architecture, ADRs, sprints |
| `tests/` | Backend and contract tests |
| `apps/web/e2e/` | Playwright smoke tests |
| `scripts/` | Dev, validation and academic audit helpers |
| `evidence/` | Sanitized verification artifacts |
| `.claude/rules/` | Portable coding-agent rules |
| `.agents/skills/` | Repository-specific agent skills |

One implementation per capability. Keep `app/` as the API until a dedicated `apps/api` package is justified.

## Development commands

See `docs/DEVELOPMENT.md`. Summary:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-app.txt
cd apps/web && npm ci
./scripts/dev.sh
```

- API: `http://127.0.0.1:8000` (legacy UI at `/legacy`)
- Web: `http://127.0.0.1:3000` (workspaces at `/w/{slug}/overview`)
- OpenAPI: `http://127.0.0.1:8000/docs`
- Migrations: `python scripts/migrate.py`
- Seed: `python scripts/seed_workspaces.py` (idempotent)

Tests: `python -m pytest -q` · `cd apps/web && npm run lint && npm run typecheck && npm run build` · `cd apps/web && npm run test:e2e`

## Coding standards

- Incremental change. Preserve academic artifacts, notebooks and validation evidence.
- Typed contracts (Pydantic, TypeScript strict).
- Domain logic stays independent of Azure SDK and React.
- Explicit provider failures. Never silently fall back from live to demo.
- Empty states for unimplemented modules; never present planned features as operational.
- Do not hardcode RetailSur financial metrics into UI components.
- Prefer small, named modules over speculative package trees.

## Testing

Prefer a small, meaningful test suite over large numbers of repetitive tests.

- Test critical behaviours, not implementation details.
- Use the cheapest appropriate testing level.
- Reuse existing fixtures and helpers; parameterize related cases.
- Avoid redundant unit, integration and E2E coverage of the same path.
- Do not use test count as a success metric.
- Do not introduce arbitrary coverage percentage targets.
- Preserve existing meaningful regression tests.

Every behaviour change needs an automated check at the cheapest level that can fail. CI must not require Azure credentials. Do not claim remote CI passed unless a real GitHub Actions run was inspected.

## Security and data

- Repository is public. No secrets, private paths, account identifiers or customer-level RetailSur records in Git, logs, screenshots or responses.
- Credentials stay in environment variables on the backend. Never in the frontend.
- Original academic datasets are non-distributable unless explicitly authorized.
- Use synthetic fixtures, public NYC 311 contracts, or previously documented aggregates with provenance.

## Azure-native principles

- Bounded application reads. Large aggregation belongs in Azure.
- Application state (workspaces, investigations metadata, UI preferences) is not the enterprise lakehouse.
- Foundry owns agent runtime. This app owns conversation UX, context assembly and governance surfaces (later sprints).

## Mock versus live

Capability states: `available`, `historical`, `demo`, `unavailable`, `planned`. Label them in API and UI. See `docs/MOCKED_VS_LIVE.md`.

## Sprint protocol

1. Read this file and the sprint spec.
2. Inspect git state; do not reset or rewrite history.
3. Plan bounded tasks.
4. Implement incrementally; run verification.
5. Update docs and `SCRATCHPAD.md`.
6. Write or update the sprint completion report with reproducible evidence.
7. Do not start the next sprint’s implementation.

## Definition of Done

A sprint is done only when its acceptance criteria are met with evidence, NYC 311 legacy behaviour still works on its documented routes, documentation matches the code, and no unauthorized data or credentials were introduced. If a mandatory criterion fails, report the sprint as **partially complete**.
