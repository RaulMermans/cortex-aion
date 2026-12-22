# Cortex Aion design system

Visual identity is taken from the product mark: charcoal black, silver-white pathways, and blaze orange `#f84800`.

## Principles

- One product, one accent. Workspace colour is an identity chip, not a second theme.
- Neutral graphite surfaces. Orange is reserved for brand, primary action, and the active module.
- Green, amber and red are semantic only.
- Hierarchy over decoration. No glass, glow, gradient cards or ornamental icons.
- Desktop is the working environment; laptop and mobile remain usable.

## Tokens

Defined in `apps/web/app/globals.css`.

| Token | Light | Dark |
|---|---|---|
| `--bg` | `#f3f3ef` | `#080808` |
| `--surface` | `#fbfbf8` | `#111111` |
| `--text` | `#141412` | `#e8e8e0` |
| `--muted` | `#5c5c56` | `#9a9a92` |
| `--accent` | `#c43200` | `#f84800` |
| `--success` | `#1f7a4d` | `#5dba86` |
| `--warn` | `#855600` | `#e0b34a` |
| `--danger` | `#b42318` | `#f07066` |

Light accent is a deeper orange so primary buttons meet WCAG AA against white. Dark accent is the mark’s `#f84800`.

Typography: Geist Sans / Geist Mono. Page titles `text-lg font-semibold`. Metrics and tables use tabular numerals.

Radius: `6px`. Elevation: a single soft shadow on floating surfaces (dialogs, palette).

## Components

Shared primitives live in `apps/web/components/ui/`:

- `Button` — primary, secondary, ghost, danger
- `Badge` — neutral, accent, muted, warn, success, danger
- `PageHeader`, `DataTable`, `EmptyState`, `Alert`

Active navigation uses `nav-active` (inset orange bar). Status chips stay compact and are not all-caps.

## Shell

- Mark + CORTEX / AION wordmark in the sidebar.
- Collapsible rail on desktop; overlay navigation below 768px.
- Breadcrumbs show the module, not a second copy of the workspace name.
- Command palette and Aion panel stay keyboard-accessible (⌘K, Escape).
- Personal density preference tightens main padding.

## Charts

One SVG set in `components/intelligence/charts.tsx`, no chart library. Series colours are the tokens `--series-1` to `--series-6` in fixed order, `--series-other` for the rest and for earlier periods, and `--grid`. Chart forms and rules: `docs/design/EXECUTIVE_EXPERIENCE.md`.

## Out of scope

Brand-asset replacement, a second UI kit, and copying another product’s interface.
