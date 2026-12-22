# ADR-018: PostgreSQL for deployed application state

- Status: Accepted (software support implemented; not yet active in Azure)
- Date: 2026-12-22
- Supersedes: ADR-007 for deployed environments. SQLite remains the local default.

## Context

Azure Container Apps offers two kinds of storage. The container's own disk is lost with every replacement, and mounted volumes are Azure Files, a network filesystem. SQLite depends on file locks that network filesystems do not reliably provide. A deployment also overlaps two revisions for a moment, so two processes can open the same state.

## Decision

1. Deployed state uses PostgreSQL through the existing SQLAlchemy models and Alembic migrations. Uploaded dataset files use a mounted volume at `CORTEX_DATA_STORAGE_PATH`; they are written once and never edited, which is safe on Azure Files.
2. SQLite is refused at startup on a network filesystem.
3. Startup takes a lock before migrating and seeding, so overlapping revisions take turns. A failed migration, or a schema newer than the release, stops startup.
4. A deployment on ephemeral SQLite still starts and reports `degraded`. `CORTEX_REQUIRE_DURABLE_STATE=1` turns that into a refusal. Making it mandatory now would break the running deployment before the operator has provisioned a database.
5. Backups are logical and portable between the two engines (`app/backup.py`).

## Alternatives

- SQLite on Azure Files: rejected, risk of corruption.
- SQLite with continuous replication to blob storage: rejected, an extra process, and overlapping revisions would still conflict.
- `pg_dump` only: rejected, it does not cover dataset files, SQLite or moving existing state to PostgreSQL. Azure's own database backups remain recommended alongside.

## Consequences

`psycopg` is a new dependency. CI runs the migration and restore tests on PostgreSQL. PostgreSQL has a running cost the operator must accept. Process-local limits still assume one replica.
