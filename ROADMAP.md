# Product engineering roadmap

Canonical sprint map for Track C (Cortex Aion product). Azure Data Platform and Microsoft Foundry remain separate tracks.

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
| v0.8 | Investigations (Sprint 08) then agent-ready OS (09A foundation; 09B Foundry tools; 09C Integration Control Plane; 10 actions) |
| v0.9 | Integration-ready product (11A customization, 11B design, 12A–12D release), including an isolated public demonstration (prepared, not deployed) |
| v1.0 | Validated Azure + Microsoft Foundry integration, governed workflows and a verified public demonstration |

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
| 09A | Aion Agent Experience (application) | Conversation UX, context, read-only tools; Foundry not connected |
| 09B | Real Foundry Business Tool Integration | Native function calls, bounded context, evidence, Agent UX |
| 09C | Integration Control Plane | Governed connections, adapters, discovery, ADF visibility — live Azure pending operator verification |
| 10 | Agent Actions & Governance | Action proposals, Approval Center, deny-by-default, dry-run, audit (implemented locally; Azure execution remains blocked) |
| 11A | Customization & Integration Hub | Modules, dashboards, templates, source onboarding, integrations (implemented locally; live Azure pending) |
| 11B | Product Design & UX Refinement | OS-wide visual audit and design-system consolidation (logo palette) |
| 12A | Security, Persistence & Reliability | Fail-closed configuration, durable state, backup, bounded consumption, observability (implemented offline; Azure activation pending) |
| 12B | End-to-End Enterprise Integration | Live sources through the published ontology, observed Azure runs, one result and evidence flow (implemented offline; live acceptance pending) |
| 12C | Executive Intelligence & Agentic Experience | Command center, visual analysis, documented statistics, contextual Aion, executive reports (implemented offline; live acceptance pending) |
| 12D | Release Qualification, Public Demo & Final Delivery | Release candidate 0.9.0-rc.1, isolated public demonstration, 17-check acceptance matrix (implemented offline; private and public Azure acceptance pending) |

## Explicitly not in these sprints

Azure resource provisioning, new ADF pipelines, Foundry agent authoring, production auth, unrestricted cloud actions, billing. Sprint 12D distinguishes deployment preparation, actual deployment and public-URL verification. Sprint 09B is integration-ready until the operator verifies a live tool-backed Foundry turn. Sprint 09C is offline-complete until the operator verifies a live authorized data read. v1.0 is not declared from offline tests.
