# ADR-007: SQLite application-state persistence

- Status: Accepted; superseded by ADR-018 for deployed environments
- Date: 2026-12-11
- Supersedes: the Sprint 01 “no durable store” clause of ADR-006 (enterprise data remains in Azure)

## Context

Sprint 02 requires persistent workspaces, membership, module configuration and local preferences. ADR-006 forbids storing the enterprise lakehouse in the application. PostgreSQL, Redis and extra daemons would complicate the default local path.

## Decision

Use **SQLite** with **SQLAlchemy 2.x** and **Alembic** migrations for application state only:

- Workspaces, memberships, local identities, preferences, versioned configuration.
- Configurable path (`CORTEX_DB_PATH` / `CORTEX_DATABASE_URL`).
- Foreign keys enabled; explicit session lifecycle; tests use isolated files.
- Startup runs `alembic upgrade head` then an idempotent seed. Startup does not drop or recreate existing data.

PostgreSQL remains a future option; models avoid SQLite-only types except JSON (portable).

## Alternatives

- JSON files — rejected (weak constraints, harder migrations).
- PostgreSQL in Compose now — rejected (mandatory extra service).
- `create_all` at startup — rejected as a production schema strategy.

## Consequences

`.gitignore` excludes database files. Docker Compose mounts a named volume for `data/`. Local isolation tests do **not** establish production multi-tenant security.
