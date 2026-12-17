# Design

Enterprise operating system, not an academic dashboard and not a generic AI SaaS template.

## Principles

- Precise typography; tabular numbers for metrics.
- Dense but readable hierarchy.
- Neutral surfaces, thin borders, one accent (teal).
- Functional colour: status chips (demo, historical, unavailable, live).
- Desktop-first workspace; sidebar + header + main + optional context panel.
- Agent surfaces: conversation first, technical execution collapsed, citations labelled verified.
- Light and dark via CSS tokens (`next-themes`).
- Every control either works or is absent. Empty modules use a planned-state panel with sprint id.

## Shell

- Persistent sidebar, collapsible.
- Workspace selector (API-backed; create, search, switch, manage).
- Breadcrumbs from the route.
- Command palette foundation (keyboard shortcut lists navigable places).
- Environment chip (`local` / `demo` / `azure`).
- Settings in Agentic OS group.
- Connections is a Data Platform table (not a vendor-logo gallery). Status chips distinguish unverified, operational, degraded, unavailable and disabled.
- Data Hub catalog uses the same compact table, filters and `PageHeader` pattern.

## Anti-patterns

Oversized gradient cards, glassmorphism, decorative charts, fake activity feeds, hardcoded RetailSur revenue in widgets.
