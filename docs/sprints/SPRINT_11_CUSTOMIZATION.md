# Sprint 11A — Customization & Integration Hub

## Objective

Make Cortex Aion configurable through business metadata and workspace configuration. Product-wide visual redesign remains Sprint 11B.

## Scope

- Persistent workspace configuration version 2
- Authoritative module registry for navigation, command palette and settings
- Business terminology derived from published ontology and display overrides
- Versioned templates: blank, retail, hospitality (plus the earlier `general` preset)
- Guided onboarding based on persisted capability state
- Configurable Overview widgets over existing services
- Saved analytical views and entity segments, with stale revision reporting
- Integration Hub over existing adapters and operator bindings
- Settings consolidation for customization versus operator-controlled integrations

## Dependencies

Sprints 02–10.

## Tasks

- Configuration schema, migration compatibility and non-destructive seed
- Hide, show and reorder optional modules; keep mandatory governance modules
- Template apply with confirmation and empty-field fill only
- Dashboard validation, workspace isolation and unavailable states
- Integration Hub status derived from observed connections
- Provider extension documentation

## Deliverables

Settings customization, Integration Hub, onboarding, tests, `docs/sprints/SPRINT_11A_COMPLETION_REPORT.md`.

## Acceptance

A workspace can hide Commerce without a code change. Investigations, Approvals, Governance and Settings remain available. Templates do not fabricate datasets or publish ontology. Existing workspaces stay compatible.

## Architecture

See ADR-017 and `docs/integrations/PROVIDER_EXTENSION.md`.

Configuration is stored on the workspace record. User display preferences live in `workspace_user_preferences`. Read-time normalization upgrades version 1 documents without writing over user values during seed.

## Security

Customization cannot enable unsupported providers, inject routes or components, execute SQL/HTTP, or bypass Sprint 09C/10 authorization. `CORTEX_LIVE_INTEGRATIONS` stays off by default.

## Exclusions

Third-party plugin marketplace, low-code builder, new BI or agent engines, cloud provisioning, Sprint 11B redesign, Sprint 12 deployment.
