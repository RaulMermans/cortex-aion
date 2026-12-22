# Sprint 12A completion report

**Software complete and verified offline. Durable state is not active in Azure, and no Azure environment was inspected or changed.** This is not a claim of production readiness.

Baseline: `main` at `638f808`. Branch: `feat/sprint-12a-security-reliability`.

## Implemented

- **Configuration**: contradictory or unsafe settings stop startup, naming the variable and never its value. An unknown environment name counts as deployed.
- **Persistence**: PostgreSQL support for deployed state, a mounted folder for dataset files, SQLite refused on network filesystems, one process migrating at a time, newer schemas refused.
- **Backup**: `python -m app.backup create|verify|restore`, portable between SQLite and PostgreSQL.
- **Agent**: no duplicate paid turns, interrupted turns are closed, conversations recover after a timeout, a daily turn limit.
- **Integrations**: one path for every provider call, with time and size limits, one retry for reads, safe error messages, an audit record, and immediate effect when the operator withdraws an approval. A stopped warehouse is never started.
- **Governance**: a decision or execution can only succeed once; blocked executions are audited.
- **Data Hub**: datasets recover when storage returns; an invalid upload name gives a clear error instead of a server failure.
- **Operations**: JSON logs with request ids, and a readiness endpoint separate from liveness.
- **Interface**: a lost answer can be resent without duplicating it; unavailable services are described correctly.
- **Supply chain**: patched web framework, a separate `security` workflow, read-only permissions for `ci`.
- `contracts/openapi.json` was regenerated. It had not been updated for several sprints, so its diff is large: it gained 56 paths, of which only the readiness endpoint is new.

## Verification

| Check | Result | Command |
|---|---|---|
| Backend tests, SQLite and PostgreSQL 16 | 122 passed | `CORTEX_TEST_POSTGRES_URL=<url> python -m pytest -q` |
| Migration up, down, up | passed | `python scripts/migrate.py`, `python -m alembic downgrade base` |
| Lint, type check, production build | passed | `npm run lint`, `npm run typecheck`, `npm run build` |
| Browser tests | 38 passed | `npm run test:e2e` |
| Containers: gateway denial, recreation, backup, database outage | passed | `scripts/durability_journey.sh` |
| SQLite backup restored into PostgreSQL and compared | identical, 344 rows and 6 files | `python -m app.backup …` |
| Dependency and secret scans | no open findings | `security` workflow |

Six consolidated backend scenarios (two also run on PostgreSQL) and one browser scenario were added. Three older tests were adjusted because they expected startup to accept configuration that is now refused, or used a fake without the current interface.

Evidence: `evidence/sprint-12a/`. Remote CI results are recorded in the pull request.

## Not verified

- PostgreSQL, Azure Files and managed identity in Azure.
- Live Databricks, ADLS, Unity Catalog, Data Factory, Gold and Foundry calls with the new limits. Provider behaviour was tested with simulated failures only.
- Whether the settings currently deployed pass the new checks.

## Known limitations

See "Remaining" in `docs/SECURITY_RELIABILITY_ASSESSMENT.md`. The main ones: a single identity, an internal API that trusts its environment, and per-process rate limits.

## Operator handoff

Follow `docs/integrations/PERSISTENCE_RECOVERY.md`:

1. Check the deployed settings **before merging**, because merging deploys.
2. Provision PostgreSQL and the file shares, then set the three variables.
3. Verify readiness and that a conversation survives a restart.
4. Schedule backups, run one restore drill, and set an Azure budget alert.

## Next

Sprint 12B is not started.
