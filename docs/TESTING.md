# Testing

## Layers

| Layer | Location | Sprint 02 |
|---|---|---|
| Domain | `tests/test_investigation.py` | Existing NYC 311 rules |
| API | `tests/test_platform.py` | Health, status, capabilities, no fallback |
| Persistence | `tests/test_workspaces.py` | Migrations, seed, CRUD, archive, restart |
| Isolation | `tests/test_isolation.py` | Config isolation, authz, provider scope |
| Data Hub | `tests/test_datasets.py` and related | Onboarding, versions, external refs, seed |
| Dataset security | `tests/test_dataset_security.py` | Cross-workspace, viewer, traversal, filters |
| Profiling / contracts | `tests/test_profiling.py`, `tests/test_contracts.py` | Deterministic fixtures |
| Migration 0002 | `tests/test_migration_data_hub.py` | Upgrade from Sprint 02 schema |
| Frontend static | `apps/web` npm scripts | lint, typecheck, production build |
| Smoke / e2e | `apps/web/e2e` | Workspaces plus Data Hub flows |

Tests use isolated temporary SQLite files. CI verifies Alembic upgrade/downgrade/upgrade.

## Not tested here

Live Azure blobs, Foundry, RetailSur serving, production identity, visual regression of every empty state.
