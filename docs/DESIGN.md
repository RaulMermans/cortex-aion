# Design

Enterprise operating system, not an academic dashboard and not a generic AI SaaS template.

The visual language follows the Cortex Aion mark: charcoal surfaces, silver type, and a single blaze-orange accent. See `docs/design/SYSTEM.md`.

## Principles

- Precise typography; tabular numbers for metrics.
- Dense but readable hierarchy.
- Neutral graphite surfaces, thin borders, one accent (logo orange).
- Functional colour: status chips (demo, historical, unavailable, live) and semantic success / warn / danger.
- Desktop-first workspace; sidebar + header + main + optional context panel.
- Agent surfaces: conversation first, technical execution collapsed, citations labelled verified.
- Light and dark via CSS tokens (`next-themes`). Dark is the default so the product matches the mark.
- Workspace accent colour is an identity chip only. It does not recolour the product chrome.
- Every control either works or is absent. Empty modules use a planned-state panel with sprint id.

## Shell

- Persistent sidebar, collapsible on desktop; overlay below 768px.
- Mark plus CORTEX / AION wordmark.
- Workspace selector (API-backed; create, search, switch, manage).
- Breadcrumbs from the route (module, not a second workspace title).
- Command palette foundation (keyboard shortcut lists navigable places).
- Environment chip (`local` / `demo` / `azure`).
- Settings in Agentic OS group.
- Connections is a Data Platform table (not a vendor-logo gallery). Status chips distinguish unverified, operational, degraded, unavailable and disabled.
- Data Hub catalog uses the same compact table, filters and `PageHeader` pattern.

## Anti-patterns

Oversized gradient cards, glassmorphism, decorative charts, fake activity feeds, hardcoded RetailSur revenue in widgets, teal or purple chrome that fights the mark.
