# Changelog

Versions follow the releases in `ROADMAP.md`. Earlier work is described in `docs/sprints/`.

## 0.9.0-rc.1 (unreleased candidate, December 2026)

### Added

- Public demonstration profile: synthetic data, a fixed list of operations, one temporary copy per visitor, no agent, no connection to Azure.
- `scripts/verify_public_demo.sh`, which checks a running demonstration from the outside.
- Aion can read the values stored with an investigation's evidence. Before, it saw only titles. Written notes and individual records stay withheld.

### Changed

- Secret and dependency scans are part of `ci`. If they fail, nothing is published or deployed.
- Evidence keeps up to 100 points of a series, the most recent ones, instead of the first 40. It states when it is partial.
- Dialogs keep the keyboard focus inside and return it afterwards. Table rows open with the keyboard.
- Contrast, link and label corrections in both themes. Layouts adapt when the Aion panel is open.
- The web application sends `X-Frame-Options`, `X-Content-Type-Options` and `Referrer-Policy`.

### Security

- The gateway refuses a request body without a stated length and no longer shares connections between clients. Before, such a body could hide a second request that skipped the gateway's checks.

### Fixed

- Found in live acceptance: the Operations view failed when a pipeline run was recorded, the Overview hid incomplete store coverage, Aion could choose a metric that cannot be calculated, grouped citations appeared as raw text, the Integration Hub ignored successful Foundry turns, and "Run analysis" could be cut off.
- The navigation and header stay in place while scrolling.
- Screens and agent context no longer say that Foundry is not configured when it is.
- Links no longer lead to disabled areas. Error messages no longer mention a local port.
- Labels in the ontology graph no longer overlap.

### Included since 0.8

Sprints 11A to 12C: customization and Integration Hub, design system, hardening, PostgreSQL state, backup and restore, live sources through the ontology, Command Center, Analytics Studio, statistics, contextual Aion and executive reports.
