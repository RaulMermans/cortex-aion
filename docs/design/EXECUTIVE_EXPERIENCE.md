# Executive experience (Sprint 12C)

Extends `docs/design/SYSTEM.md`. It covers what changed and why.

## What the audit found

The application was run and reviewed before any change (`evidence/sprint-12c/before/`).

| Reader | Problem | Effect |
|---|---|---|
| Executive | Overview led with one arbitrary count ("40") and a chart of four equal bars | No idea how the business was doing |
| Executive | No period, comparison or list of what needs attention | Could not see change or risk |
| Executive | Setup text was presented as the next action | Administration ahead of the business |
| Analyst | Nine technical controls came before any chart, and nothing appeared until Run was pressed | Slow first answer |
| Analyst | No comparison, statistics or shareable address; one filter only | Work ended in exports |
| Everyone | Aion was hidden on small screens and never received what the person had selected | Answers could not refer to the screen |
| Operations | Findings could not move into a report, and only investigations could be exported | Evidence was retyped |

## Direction

- **Answer first.** Every page opens on a calculated result. Options follow it.
- **Questions as structure.** The command center has four headings: what is happening, what has changed, what to investigate, what needs attention.
- **One accent.** Orange marks the current series, the selected item and the main action. Comparisons are a gray dashed line. Rises and falls are not green and red, because the application does not know which one is good.
- **Fewer frames.** Related figures share one panel divided by lines. Badges are kept for data kind and status.
- **Say what is missing.** Where a comparison, number or chart is not possible, the reason takes its place.

## Pages

**Command center** (Overview). Key figures with change and trend, one main chart, one breakdown, findings, attention list, questions for Aion, and open work. Period, comparison and view are at the top. Four views (Executive, Finance, Operations, Analyst) are saved arrangements of the same data. They are not roles and grant no access.

**Analytics Studio** (Intelligence). Metric list on the left, result in the centre, detail in tabs: findings, statistics, contributing groups, relationship, records and source. The page address holds the analysis, so it can be reloaded or shared. Metrics from connected sources run only when a person presses Run analysis.

**Executive report.** An outline on the left, the document on the right. The browser stores only the outline, and the server recalculates every number. Text by Aion is marked and can only come from a stored answer. Exports: print or PDF through the browser, Markdown and JSON.

**Aion panel.** Shows what Aion is looking at. Every "Explain" action prepares a question and nothing is sent until the person presses Send.

## Charts

One set in `components/intelligence/charts.tsx`, drawn as SVG without a library.

| Form | Used for |
|---|---|
| Line | Time. Gaps for missing days, faint dashes for incomplete weeks and months |
| Bars, stacked bars | Comparing periods or categories; composition only when the parts add up |
| Ranked bars | Categories, with a mark for the earlier value |
| Heatmap | Category by time |
| Histogram, scatter | Distribution; two metrics |
| Table | Exact values, always available |

Six series colours are defined for each theme and were checked for colour-blind separation and contrast. Further groups are combined as "Other". Colour follows the item, so hiding one series does not repaint the rest. Charts can be read with the arrow keys and selected with Enter.

## Checked

Dark and light themes at 1440 px, and 390 px for the main pages: no page overflow and no clipped text. Wide heatmaps and tables scroll inside their panel. The new screens were reviewed against the Vercel web interface guidelines. This was not a full accessibility audit, and no screen reader was used.
