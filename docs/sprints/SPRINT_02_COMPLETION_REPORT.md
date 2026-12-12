# Sprint 02 completion report

Status: **complete**. Merged to `main` as PR #3 (`e076574`). Final head before merge: `34aefa3`. Inspected remote CI on that head: GitHub Actions run `48893090678` **success**.

First remote CI on this branch (`ci` run [48892276670](https://github.com/RaulMermans/cortex-aion/actions/runs/48892276670)) failed on **backend**: `python scripts/migrate.py` could not import `app`. Follow-up `eda74b2` inserts the repository root on `sys.path` in migrate/seed scripts and sets `PYTHONPATH` on the Alembic step.

Inspected success: `ci` run [48892765848](https://github.com/RaulMermans/cortex-aion/actions/runs/48892765848) (`pull_request`, 23:52 Europe/Madrid). Jobs **backend**, **frontend**, and **smoke** all **success**. Matching `push` run [48892760818](https://github.com/RaulMermans/cortex-aion/actions/runs/48892760818) also succeeded. Alembic verification and pytest ran in the backend job.

## 1. Executive summary

Sprint 02 replaces the Sprint 01 read-only workspace catalog with a persistent SQLite-backed workspace engine. Users can create, configure, switch, archive and restore independent business environments. RetailSur is the primary enterprise workspace. Horizon Hospitality is an explicitly synthetic second workspace. NYC 311 is preserved as legacy academic functionality and is no longer a default product workspace.

## 2. Initial repository state

- Branch at audit: local `main` was stale (`265232f`). Fetched `origin/main`.
- Verified merge: `83313ba` (PR #2). Sprint 01 head: `7198b44`.
- Remote CI for `83313ba`: GitHub Actions `ci` run 48889157556, **success**.
- Working tree after fast-forward: clean.
- Branch for this sprint: `cursor/sprint-02-workspace-engine-37fb`.

## 3. Product scope changes

- RetailSur is the primary enterprise workspace in the OS.
- Horizon Hospitality demonstrates that the platform is not coupled to RetailSur.
- NYC 311 is not a selectable default workspace and is not in generic Overview/navigation.

## 4. NYC 311 legacy preservation

Preserved: ADF JSON, investigation domain/API (`GET /api/investigation`, `GET /api/v1/investigations/nyc311`), legacy HTML (`/`, `/legacy`), `tests/test_investigation.py`, academic docs, git history.

OS route: `/investigations/nyc311` labelled as legacy.

## 5. Implemented workspace architecture

- Domain: typed workspace + versioned configuration (modules, provider refs, metadata, preferences).
- Lifecycle: `active` / `archived` (restore preserves configuration; no hard delete).
- Service/repository layer separate from HTTP.
- Workspace-scoped Next.js routes: `/w/{slug}/…`.
- Sidebar and command palette consume the module registry + enabled modules.

## 6. Persistence and migration decisions

ADR-007: SQLite + SQLAlchemy 2.x + Alembic. Path via `CORTEX_DB_PATH` / `CORTEX_DATABASE_URL`. Foreign keys on. Isolated temp DBs in tests. Startup upgrades schema; seed is idempotent and does not overwrite user edits or reactivate archives.

## 7. API contract changes

Added workspace CRUD, archive/restore, configuration, modules, capabilities, preferences, bootstrap, module catalog. `GET /api/v1/workspaces` now reports `persistence: sqlite` and excludes NYC 311. Legacy investigation routes unchanged.

## 8. Workspace isolation model

Server-controlled local identity (`CORTEX_LOCAL_IDENTITY_ID`). Membership roles owner/editor/viewer. Authorization is not derived from the UI. Isolation tests do **not** claim production multi-tenancy.

## 9. Module registry architecture

`app/modules/registry.py` is authoritative. Distinguishes enabled, disabled, implemented, planned, and unavailable (missing provider). Overview and Settings are always available.

## 10. Frontend routing changes

Root `/` redirects to the preferred or default workspace. Generic Sprint 01 routes redirect into `/w/{slug}/…`. Unknown workspaces show an error without substituting another business.

## 11. Screenshots

- `evidence/sprint-02/ui-retailsur-overview.png`
- `evidence/sprint-02/ui-horizon-overview.png`
- `evidence/sprint-02/ui-workspace-create.png`
- `evidence/sprint-02/ui-settings.png`
- `evidence/sprint-02/ui-legacy-nyc311.png`

## 12. Actual commands executed

```text
git fetch origin main
python3 -m pytest -q                          # 29 passed
cd apps/web && npm run lint                   # exit 0
cd apps/web && npm run typecheck              # exit 0
cd apps/web && npm run build                  # Next.js 15.5.9, exit 0
cd apps/web && CI=true npx playwright test    # 11 passed
python3 scripts/export_openapi.py
```

## 13. Backend test results

`29 passed` (`evidence/sprint-02/pytest.txt`). NYC 311 domain tests retained.

## 14. Frontend build results

Lint, typecheck and production build passed (`evidence/sprint-02/frontend-build.txt`).

## 15. Playwright results

`11 passed` (`evidence/sprint-02/e2e.txt`): RetailSur Overview, Horizon switch, create+refresh, disable module + direct URL, archive/restore, unknown workspace, backend unavailable, legacy NYC 311.

## 16. Security review

No secrets committed. SQLite gitignored. Local identity is not taken from request headers. Foundry remains unconfigured. Local isolation is not production IAM.

## 17. Mocked versus live

See `docs/MOCKED_VS_LIVE.md`. RetailSur data is historical evidence, not live. Agent is `not_configured`. No false live-data claims on Overview.

## 18. Known limitations

- Local identity is a development control, not Entra ID.
- SQLite is not the future production control-plane database.
- Workspace investigations (Sprint 08) are not implemented; NYC 311 stays on the legacy route.
- Compose still installs dependencies at container start.

## 19. Definition of Done checklist

| Criterion | Result |
|---|---|
| Sprint 01 baseline audited | Yes (`83313ba`, CI success) |
| Academic Azure artifacts intact | Yes |
| NYC 311 legacy preserved, not a product dependency | Yes |
| NYC 311 not a default workspace | Yes |
| RetailSur primary workspace | Yes |
| Horizon Hospitality synthetic workspace | Yes |
| Create workspace in UI | Yes |
| Persistent store / survive restart | Yes |
| Idempotent seed | Yes |
| Edit metadata and modules | Yes |
| Archive / restore | Yes |
| Context in routes | Yes |
| Isolation + local authz | Yes |
| Shared module registry navigation | Yes |
| Workspace-aware Overview | Yes |
| Foundry unconfigured | Yes |
| No false live data | Yes |
| Migrations reproducible | Yes |
| Regression + new tests | Yes |
| Frontend lint/typecheck/build | Yes |
| Playwright | Yes |
| Local without Azure credentials | Yes |
| No secrets committed | Yes |
| Docs match implementation | Yes |
| Remote CI this branch | **success** on `eda74b2`: run 48892765848 (PR) and 48892760818 (push). Jobs backend, frontend, smoke. Prior fail 48892276670. |

## 20. Sprint 03 readiness

The workspace engine can bind future datasets, ontology, metrics and agent context to an explicit workspace ID. Do not start Sprint 03 in this change set.
