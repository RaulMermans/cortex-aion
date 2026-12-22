# Sprint 12D — Release Qualification, Public Demo & Final Delivery

**Goal:** make the finished product trustworthy, coherent and demonstrable. No new business area.

**Status:** release-candidate-ready, verified offline. Private and public Azure acceptance are pending. See `SPRINT_12D_COMPLETION_REPORT.md`.

## Scope

1. Audit of the product and fixes for P0 and release-relevant P1 findings.
2. A public demonstration profile that is separate from the private instance (ADR-019).
3. Security and dependency checks that block deployment.
4. A single live acceptance matrix with 17 checks.
5. README, release notes, changelog and evidence for release candidate 0.9.0-rc.1.

## Boundaries

- No Azure change, public deployment, tag or release.
- No live agent in the public demonstration.
- The owner-only gateway and the internal API stay as they are.
- No new Foundry tool, report engine or workflow engine.

## Journeys

| Journey | Automated check |
|---|---|
| Executive intelligence, analysis, agentic investigation, proposal | `e2e/executive.spec.ts`, `e2e/intelligence.spec.ts` |
| Governed decision | `e2e/governance.spec.ts`, `e2e-demo/visitor.spec.ts` |
| Executive report and export | `e2e/executive.spec.ts`, `test_report_is_correct_labelled_and_bounded` |
| Integration management | `e2e/connections.spec.ts`, `e2e/enterprise-integration.spec.ts` |
| Workspace customization | `e2e/customization.spec.ts`, `e2e/workspace.spec.ts` |
| Failure recovery | `e2e/smoke.spec.ts`, `e2e/enterprise-integration.spec.ts`, `scripts/durability_journey.sh` |
| Same figure on every surface | `test_one_figure_is_the_same_on_every_surface` |
| Public visitor, restrictions and isolation | `e2e-demo/visitor.spec.ts`, `tests/test_public_demo.py`, `scripts/verify_public_demo.sh` |

## Gates

A: software candidate. B: private Azure acceptance. C: public demonstration acceptance. Version 1.0 needs all three.
