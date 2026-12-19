# Sprint 11A completion report

Software implementation is **complete for offline customization**. Live Azure / Foundry acceptance remains operator-side and was not claimed.

## Baseline

- Remote `main` at start: `faa7258` (PR #30, Sprint 10).
- Sprint 10 CI on `main`: workflow `ci` run 50471829422 succeeded (backend, frontend, smoke).
- Branch: `cursor/feat-sprint-11a-customization-e4f2`.
- Application version: `0.9.0`.
- Migration `0012_workspace_customization`: `workspace_user_preferences`.

## Implemented

- Workspace configuration version 2: name/description remain on the workspace record; industry, modules, module order, terminology, display preferences, dashboard and onboarding are persisted. Version 1 documents normalize on read. Seed does not overwrite existing workspaces.
- Authoritative module registry with mandatory flags. Optional modules can be hidden and reordered. Overview, Investigations, Governance, Approvals and Settings stay available. Visibility is not authorization.
- Terminology resolution from published ontology labels and workspace overrides. Canonical identifiers are unchanged.
- Versioned templates: blank, retail, hospitality, plus the earlier `general` preset. Apply requires confirmation and fills empty configuration only. Templates never create datasets, publish ontology or provision cloud resources.
- Guided onboarding based on persisted workspace, connection, dataset, ontology and saved-view state. Nonessential steps can be skipped. Completing a form does not mark a workspace ready.
- Configurable Overview widgets over existing Intelligence, Operations, Integrations, Investigations and Governance services. Unavailable sources render as unavailable.
- Saved analytical views and entity segments listed with stale revision notes.
- Integration Hub over existing bindings, connections and verification. Secrets are not shown. `CORTEX_LIVE_INTEGRATIONS` stays off.
- Settings sections for General, Modules, Template, Dashboard, Integrations, Governance and System.
- Provider extension contract documented without a plugin runtime.

## Architecture

See ADR-017 and `docs/integrations/PROVIDER_EXTENSION.md`. Cortex Aion owns configuration, templates, dashboards and the Integration Hub view. Azure and Foundry remain the data and agent engines.

## Authorization limitations

Local identity remains process-configured (`CORTEX_LOCAL_IDENTITY_ID`). Workspace membership is enforced. This is not production-grade multi-user IAM. Operators still control bindings, live integration flags and cloud credentials.

## Tests (local)

| Check | Result |
|---|---|
| `python -m pytest -q` | 114 passed |
| Playwright | 35 passed (including 2 Sprint 11A journeys) |
| lint, typecheck, production build | passed |

Remote GitHub CI on commit `1bb7506` was inspected:

| Workflow | Run | Result |
|---|---|---|
| `ci` (pull request) | [50475103655](https://github.com/RaulMermans/cortex-aion/actions/runs/50475103655) | backend, frontend, smoke succeeded; pytest 114 passed; Playwright 35 passed |
| `ci` (push) | [50475089987](https://github.com/RaulMermans/cortex-aion/actions/runs/50475089987) | backend, frontend, smoke succeeded |
| `api-container` | [50475103631](https://github.com/RaulMermans/cortex-aion/actions/runs/50475103631) | build-smoke succeeded; publish and deploy skipped |
| `web-container` | [50475103604](https://github.com/RaulMermans/cortex-aion/actions/runs/50475103604) | build-smoke succeeded; publish skipped |

Evidence: `evidence/sprint-11a/`.

## Known limitations

- Full OS visual redesign remains Sprint 11B. Narrow mobile layouts collapse the sidebar; some dense tables still need horizontal space.
- Horizon chart axis labels can truncate.
- Command palette still marks planned modules as Planned while the sidebar uses a quieter soon label.
- Blank workspace demonstration is available through templates; it is not a seeded default workspace.
- Live Azure reads and Foundry turns remain unverified.

## Sprint 11B

Not started.
