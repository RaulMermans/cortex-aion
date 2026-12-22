# Sprint 12C — Executive Intelligence & Agentic Experience

**Goal:** turn the existing data, semantic, agent and governance services into one experience that executives, analysts and operators can use.

**Status:** implemented and verified offline. Live Azure and Foundry acceptance is pending. See `SPRINT_12C_COMPLETION_REPORT.md`.

## Scope

1. Overview becomes the command center: figures with comparisons, change, attention, findings.
2. Intelligence becomes a visual analysis workspace with period comparison and statistics.
3. Deterministic statistics and findings with documented rules (`docs/STATISTICAL_METHODS.md`).
4. Aion receives the selected observation, recalculated by the server.
5. Observation → investigation → evidence → proposal → human decision, using existing services.
6. Executive reports with sources and limits.
7. Four saved dashboard views.

## Boundaries

- No new module, chart library, analytics engine, agent runtime or Foundry tool.
- No Azure change, automatic Foundry call, warehouse start or pipeline run.
- `IntelligenceService.query` stays the only way to calculate a metric.
- Views change arrangement, never access.
- No forecasts, targets, risk scores or claims about cause.

## Acceptance journeys

| Journey | Automated check |
|---|---|
| A. Executive analysis | `executive.spec.ts`, first test; `test_period_comparison_drivers_and_findings_use_real_records` |
| B. Statistical exploration | `executive.spec.ts`, second test; `test_statistics_match_known_values_and_refuse_small_samples` |
| C. Agentic investigation | `executive.spec.ts`, first test; `test_aion_receives_the_selected_observation_recalculated` |
| D. Executive report | `executive.spec.ts`, third test; `test_report_is_correct_labelled_and_bounded` |
| E. Unavailable live data | `executive.spec.ts`, third test; `test_live_dashboard_reads_the_source_once_and_never_substitutes` |

Sprint 12D (public demo and final release) is out of scope.
