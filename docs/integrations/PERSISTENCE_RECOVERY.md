# Persistence and recovery runbook

For the operator. The software side is implemented and tested locally. **None of it has been activated or verified in Azure.**

## What is stored where

| State | Local | Deployed |
|---|---|---|
| Workspaces, preferences, dataset metadata, ontology, views, segments, connections, investigations, conversations, proposals, approvals, audit | SQLite, `data/cortex.sqlite` | PostgreSQL |
| Uploaded dataset files | `data/dataset-files/` | Mounted Azure Files share |
| Enterprise data | never stored | never stored |

The public demonstration is outside this runbook: it has no lasting state and must not receive a database or a mount.

## Before merging Sprint 12A

Merging deploys automatically, and the new release refuses to start with contradictory settings. Check the API container app first:

- `CORTEX_AGENT_HARNESS` is not set.
- If Foundry, live integrations or live Gold is enabled, `CORTEX_AUTH=managed_identity`.
- `CORTEX_FOUNDRY_ENABLED=1` comes with a valid project endpoint and agent name.
- `CORTEX_LIVE_INTEGRATIONS=1` comes with at least one complete binding: Databricks with allowed catalogs, ADLS with allowed containers, or all three Data Factory values.
- Numeric limits are within the maximums in `app/config.py`.

If something is wrong, the revision never becomes ready and the log shows `startup_failed`. The deployment job reports the failure; it does not roll back.

The current deployment keeps working on ephemeral SQLite and reports `degraded`.

## Activate durable state

1. Create an Azure Database for PostgreSQL flexible server (16 was tested) and an empty database. Allow access only from the Container Apps environment.
2. Create a dedicated application user that owns that database. It needs to create tables.
3. Create an Azure Files share, add it to the Container Apps environment and mount it in the API app, for example at `/mnt/cortex/files`. The container runs as a non-root user; set mount options if the startup write test fails. Mount a second share for backups, for example `/mnt/cortex/backups`.
4. Store the connection string as a Container Apps secret and reference it. Never put it in a plain variable or a workflow.

   | Variable | Value |
   |---|---|
   | `CORTEX_DATABASE_URL` | secret reference: `postgresql://<user>:<password>@<server>/<database>?sslmode=require` |
   | `CORTEX_DATA_STORAGE_PATH` | `/mnt/cortex/files` |
   | `CORTEX_REQUIRE_DURABLE_STATE` | `1` |

   Percent-encode special characters in the password. `sslmode` is mandatory.
5. Keep the maximum at one replica.
6. From inside the environment, `GET /api/v1/health/ready` must show `backend: postgresql`, `durability: durable` and `status: ready`. A temporary (EmptyDir) mount looks the same as a durable one to the application, so confirm the volume type yourself.
7. Create a conversation, restart the revision and check it is still there.

Existing state in the running container is lost at this switch unless you back it up first and restore it into the new database.

## Back up

```bash
python -m app.backup create /mnt/cortex/backups/cortex-<date>.tgz
python -m app.backup verify /mnt/cortex/backups/cortex-<date>.tgz
```

Safe while the application runs. The archive holds one consistent snapshot of every table, the dataset files it refers to, the schema version, row counts and checksums. Operator binding details are left out; startup rebuilds them. Files already missing are counted in `missing_files`.

The archive contains conversations and uploaded data. Keep it private. Checksums detect damage, not deliberate tampering.

Scheduling is yours: a Container Apps job with the same image, variables and mounts, running the commands above daily and before every release that adds a migration. Keep PostgreSQL's automatic backups on as well. Nothing deletes old archives.

## Restore

Restore writes only into an empty database and refuses otherwise. It never overwrites a different existing file.

1. Create a new empty database and an empty files folder. Leave the damaged ones untouched.
2. Run `python -m app.backup restore <file>` with `CORTEX_DATABASE_URL` and `CORTEX_DATA_STORAGE_PATH` pointing to the new locations. All checksums are verified before anything is written.
3. Point the application to the new locations and check readiness and a known conversation.
4. Remove the old database only after that.

If a restore is interrupted, start again with another empty database. A backup from an older release is migrated automatically; a newer one needs the matching release. The same command moves SQLite state into PostgreSQL.

## Rolling back a release

Rolling back the image does not roll back the database.

- No migration in the release: redeploy the previous image.
- With a migration: the previous image refuses to start on the newer schema. Prefer fixing forward. Otherwise restore the backup taken before the release into a new database and deploy the previous image against it. Anything written since is lost.

Releases before Sprint 12A also refuse to start on the newer schema (checked locally); their message is a plain Alembic error.

Sprint 12A adds migration `0013_agent_turn_integrity`. It closes unfinished agent turns and adds two uniqueness rules. It deletes no rows.
