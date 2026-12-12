# Testing

## Layers

| Layer | Location | Sprint 02 |
|---|---|---|
| Domain | `tests/test_investigation.py` | Existing NYC 311 rules |
| API | `tests/test_platform.py` | Health, status, capabilities, no fallback |
| Persistence | `tests/test_workspaces.py` | Migrations, seed, CRUD, archive, restart |
| Isolation | `tests/test_isolation.py` | Config isolation, authz, provider scope |
| Frontend static | `apps/web` npm scripts | lint, typecheck, production build |
| Smoke / e2e | `apps/web/e2e` | RetailSur, Horizon, create, archive, disabled modules |

Tests use isolated temporary SQLite files. CI verifies Alembic upgrade/downgrade/upgrade.

## Not tested here

Live Azure blobs, Foundry, RetailSur serving, production identity, visual regression of every empty state.
