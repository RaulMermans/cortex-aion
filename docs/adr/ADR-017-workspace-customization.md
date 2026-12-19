# ADR-017: Workspace customization as application configuration

- Status: Accepted
- Date: 2026-12-19
- Relates to: ADR-005, ADR-006, ADR-009, ADR-015, ADR-016

## Context

Sprint 11A must let an organization adapt Cortex Aion to its business model without forking the core application. Existing workspaces already persist module lists and provider references. That model could not express terminology, dashboard composition, template provenance, onboarding state or per-user display preferences. Industry-specific UI branches would couple the product to RetailSur or Horizon.

## Decision

1. **Configuration version 2.** Workspace JSON stores enabled modules, module order, terminology, dashboard widgets, onboarding state and template identity. Version 1 documents are normalized on read. Migrations and seed do not overwrite existing user configuration.
2. **Templates are starting points.** A small versioned registry (`blank`, `retail`, `hospitality`, plus the earlier `general` preset) supplies recommended modules, terminology and dashboard defaults. Applying a template requires explicit confirmation, fills empty configuration only, never publishes ontology, never creates datasets and never provisions cloud resources.
3. **The module registry remains authoritative.** Navigation, command palette and settings consume the same catalog. Optional modules may be hidden or reordered. Mandatory modules (Overview, Investigations, Governance, Approvals, Settings) stay available. Visibility is not authorization.
4. **Terminology is display metadata.** Labels resolve from published ontology names when possible, then from workspace overrides. Canonical identifiers, API contracts and ontology revisions stay unchanged.
5. **Dashboards compose existing services.** Overview widgets call Intelligence, Operations, Integrations, Investigations and Governance. Unavailable sources render as unavailable. Widgets cannot inject routes, components, SQL or HTTP.
6. **Integration Hub is a view over the control plane.** Provider status is derived from operator bindings and observed connection verification. No new connectors or plugin runtime are introduced.

## Alternatives

- Hardcode retail and hospitality UI branches — rejected (not configurable).
- Store customization only in the browser — rejected (not durable or workspace-scoped).
- Dynamic connector marketplace — rejected (security and Track A/B boundaries).

## Consequences

Migration `0012` adds `workspace_user_preferences`. Existing workspaces remain compatible through read-time normalization. Sprint 11B still owns the OS-wide visual redesign. Live Azure and Foundry acceptance remain operator-side.
