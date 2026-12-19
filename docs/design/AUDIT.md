# Sprint 11B visual audit

Inspected against `origin/main` at `accb5b0` (Sprint 11A), running locally at 1440×900 in light and dark.

## Problems found

1. **Accent fought the mark.** CSS tokens were teal. RetailSur overrode `--accent` with `#0f766e`; Horizon used `#7c3aed`. The logo is black, silver and `#f84800`.
2. **Repeated identity.** Sidebar wordmark, workspace switcher, breadcrumbs and page title all restated the workspace name. Industry was an uppercase kicker.
3. **Card noise.** Overview, Intelligence filters and metric lists were grids of bordered boxes with large padding.
4. **Chart labels.** Vertical bars truncated labels at seven characters (`Dining …`).
5. **Uppercase chrome.** Badges, table headers and section kickers used small-caps tracking as decoration.
6. **Navigation density.** Groups stayed fully labelled; mobile still reserved a 64px rail.
7. **Command palette vs sidebar.** Planned modules were labelled `Planned` in the palette and `soon` in the sidebar.
8. **Density preference unused.** Settings stored compact/comfortable but the shell ignored it.

## Resolution

| Issue | Change |
|---|---|
| Palette | Graphite + logo orange tokens; workspace colour only on identity chips |
| Shell | CORTEX / AION wordmark, orange active rail, overlay nav on small viewports |
| Overview | KPI strip, charts with space, operations grouped without nested cards |
| Intelligence | Compact metric list, filters without a wrapping card |
| Charts | Rotated labels, y-axis ticks |
| Type | Page titles `lg`; badges no longer force uppercase |
| Density | Compact reduces main padding |
| Palette labels | `soon` in both surfaces |

Before captures: `evidence/sprint-11b/before/`. After captures: `evidence/sprint-11b/after/`.

## Remaining limitations

Dense analytical tables still scroll horizontally by design. Formal accessibility certification is not claimed. Live Azure / Foundry verification remains operator-side.
