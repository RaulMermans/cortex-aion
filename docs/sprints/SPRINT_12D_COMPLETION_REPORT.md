# Sprint 12D completion report

**Release-candidate-ready: 0.9.0-rc.1, verified offline.** No Azure service was contacted or changed. The public demonstration is not deployed, and no tag or release exists.

Baseline: `main` at `6de4192`. Branch: `feat/sprint-12d-release-qualification`. Findings, threat model and measurements: `docs/releases/QUALIFICATION_v0.9.0-rc.1.md`.

## Gates

| Gate | State |
|---|---|
| A. Software candidate | Met offline; GitHub CI result in the pull request |
| B. Private Azure | Pending operator, checks 1 to 15 |
| C. Public demonstration | Pending operator, checks 16 and 17 |

## Delivered

| Area | Result |
|---|---|
| Audit | One P0 and nine P1 findings fixed; open ones listed with priority |
| Public demonstration | Separate default-deny profile, one temporary copy per visitor, entry page with four starting points, labelled example replies from Aion |
| Gap closure | Aion reads the values of stored evidence; long series keep their latest points; one figure checked across every surface |
| Delivery | Secret and dependency scans block publishing and deployment |
| Interface | Keyboard, focus, contrast, sticky navigation, narrow layouts, honest messages |
| Documents | README, changelog, release notes, 17-check matrix, demonstration runbook, ADR-019, architecture diagram. Academic content moved to `docs/ACADEMIC_FOUNDATIONS.md` |

## Verification

| Check | Result | Command |
|---|---|---|
| Backend, SQLite and PostgreSQL 16 | 137 passed | `CORTEX_TEST_POSTGRES_URL=<url> python -m pytest -q` |
| Lint, type check, production build | passed | `npm run lint`, `npm run typecheck`, `npm run build` |
| Private browser journeys | 43 passed | `npm run test:e2e` |
| Public demonstration journeys | 2 passed | `npm run test:e2e:demo` |
| Public demonstration in containers | passed | `scripts/verify_public_demo.sh <address> <origin>` |
| Private gateway in containers | passed | Smoke test in `web-container.yml` |
| Recreation, backup, database outage | passed | `scripts/durability_journey.sh` |
| Upgrade from `6de4192` and back | passed | Manual, SQLite |
| Secrets in Git history, Python and web packages | none found | `security.yml` |

Four backend tests and two browser journeys were added.

## Decisions

- **Report outlines stay in the browser.** The export is the lasting copy, and server storage would need a migration for little gain.
- **A live agent is not possible in the demonstration.** The API refuses to start with a Foundry setting. The conditions for changing that are in the runbook.
- **Version 0.9.0-rc.1, not 1.0.** Gates B and C are open.

## Not verified

- Anything in Azure, including sign-in, durable state and network separation.
- A real Foundry answer that uses the evidence values.
- Firefox, Safari and screen readers.
- The demonstration behind Azure's own ingress.

## Operator handoff

1. Review and merge. Merging deploys both private applications. No migration and no new setting.
2. Work through checks 1 to 15 in `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`. Check 5 needs PostgreSQL.
3. Deploy the demonstration with `docs/integrations/PUBLIC_DEMO_DEPLOYMENT.md`, then do checks 16 and 17.
4. When all three gates are met, decide on `v1.0.0`.

If CI fails on `main` because of a new advisory, deployment waits. Update the package, or except the advisory by name in `security.yml` through review.
