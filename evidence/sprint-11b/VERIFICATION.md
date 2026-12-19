# Sprint 11B verification

## Local

| Check | Result |
|---|---|
| pytest | 114 passed |
| `apps/web` lint | passed |
| `apps/web` typecheck | passed |
| `apps/web` production build | passed |
| Playwright (`CI=true`) | 37 passed |

## Visual review

Inspected after screenshots at 1440×900 (dark default), light Overview, 1024 Intelligence, and ~390 Overview.

- Accent matches the mark (`#f84800` dark / `#c43200` light).
- Active module uses an orange inset rail.
- Overview KPIs no longer sit in a leftover grey grid.
- Horizon chart labels (`checked_in`, `cancelled`) are rotated and readable.
- Mobile Overview uses a hamburger; the rail is not a permanent 64px strip.

Before: `evidence/sprint-11b/before/`. After: `evidence/sprint-11b/after/`.
