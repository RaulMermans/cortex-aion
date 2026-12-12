# Product engineering roadmap

Canonical twelve-sprint map for Track C (Cortex Aion product). Azure Data Platform and Microsoft Foundry remain separate tracks.

Sprint specifications: `docs/sprints/`. This file is the overview; sprint docs are the execution detail.

## Releases

| Release | Meaning |
|---|---|
| v0.1 | NYC 311 data foundations (implemented, audited) |
| v0.2 | Closure integrity review application (code implemented; live Azure acceptance pending) |
| v0.3 | RetailSur enterprise lakehouse (historical run validated; parameterized cloud rerun pending) |
| v0.4 | Platform foundation (Sprint 01) |
| v0.5 | Business data core (Sprints 02–04) |
| v0.6 | Enterprise intelligence (Sprint 05) |
| v0.7 | Entity explorer (Sprint 06) and Data Operations (Sprint 07) |
| v0.8 | Investigations (Sprint 08 implemented locally) then agent-ready OS (Sprints 09–10) |
| v0.9 | Integration-ready product (Sprints 11–12), including a planned Azure-native public demo |
| v1.0 | Validated Azure + Microsoft Foundry integration (**outside** these twelve local sprints) |

## Sprints

| Sprint | Name | Objective |
|---|---|---|
| 01 | OS Foundation | Documentation, local app shell, modular API, provider boundaries, CI |
| 02 | Multi-workspace Engine | Persistent workspaces, isolation, configuration (RetailSur primary; NYC 311 legacy) |
| 03 | Data Hub & Dataset Onboarding | Workspace-scoped catalog, local onboarding, profiles, contracts, Azure descriptors |
| 04 | Business Ontology Engine | Object types, links, semantic properties — dataset-agnostic (implemented) |
| 05 | Business Intelligence Engine | Semantic metrics, governed views, no hardcoded RetailSur KPIs |
| 06 | CRM & Enterprise Entity Explorer | Flexible entity exploration (Attio-like), read-first |
| 07 | Data Operations Center | Pipeline status surfaces, quality, freshness — consuming Track A outputs (implemented) |
| 08 | Business Investigations & Decision Center | Evidence-driven cases, hypotheses, findings and decisions (implemented locally) |
| 09 | Aion Agent Experience | Conversation UX + simulated provider; Foundry contract unchanged |
| 10 | Agent Actions & Governance | Proposed actions, approvals, audit — no local tool runtime |
| 11 | Customization & Extensibility | Workspace modules, views, configuration |
| 12 | Release Engineering & Integration Readiness | Hardening, public Azure demo plan, integration checklists toward v0.9 |

## Explicitly not in these sprints

Azure resource provisioning, new ADF pipelines, Foundry agent authoring, production auth, cloud deployment during sprints 01–11, billing. Sprint 12 documents a public Azure demo; it does not provision it by default.
