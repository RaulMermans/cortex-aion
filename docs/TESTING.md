# Testing

## Policy

Prefer a small, meaningful suite over repetitive tests. Cover critical behaviours at the cheapest level. Reuse fixtures. Do not treat test count or coverage percentages as success metrics.

## Layers

| Layer | Location | Notes |
|---|---|---|
| Domain | `tests/test_investigation.py` | NYC 311 rules |
| API | `tests/test_platform.py` | Health, status, capabilities, no fallback |
| Persistence | `tests/test_workspaces.py` | Migrations, seed, CRUD, archive, restart |
| Isolation | `tests/test_isolation.py` | Config isolation, authz, provider scope |
| Data Hub | `tests/test_datasets.py` and related | Onboarding, versions, external refs, seed |
| Dataset security | `tests/test_dataset_security.py` | Cross-workspace, viewer, traversal, filters |
| Profiling / contracts | `tests/test_profiling.py`, `tests/test_contracts.py` | Deterministic fixtures |
| Migrations | `tests/test_migration_data_hub.py` | Upgrade from Sprint 02 schema through ontology |
| Ontology | `tests/test_ontology.py` | Persistence, Horizon identity, invalid defs, version remap, isolation |
| Intelligence | `tests/test_intelligence.py` | Published context, Horizon reference metrics, grouping, unavailable states, saved views |
| Entities | `tests/test_entities.py` | Record resolution, relationships, scoped metrics, segments, pre-flight semantics |
| Operations | `tests/test_operations.py` | Historical evidence, quality aggregation, lineage isolation, freshness/alerts, related-record regressions |
| Investigations | `tests/test_investigations.py` | Lifecycle, immutable evidence, reasoning/report, isolation, Sprint 07 lineage/seed regressions |
| Aion Agent | `tests/test_agent.py`, `tests/test_foundry_provider.py` | Ownership, tools, citations, Foundry continuation, budgets, production harness lockout |
| Integrations | `tests/test_integrations.py` | Connection lifecycle, discovery isolation, semantic SQL safety, labelled ADF fixtures, 09B toolset regression |
| Enterprise journeys | `tests/test_enterprise_integration.py` | Gold, Databricks, ADF and Horizon end to end over simulated providers |
| Governance | `tests/test_governance.py` | Proposal lifecycle, deny-by-default policy, isolation, approval integrity, blocked external execute, audit |
| Customization | `tests/test_customization.py` | Configuration compatibility, templates, mandatory modules, dashboard isolation, integration/governance preservation |
| Hardening | `tests/test_hardening.py` | Unsafe configuration, isolation, migration, backup, provider failure, limits and log content |
| Durability journey | `scripts/durability_journey.sh` | Local containers with PostgreSQL: recreation, backup, database outage |
| Frontend static | `apps/web` npm scripts | lint, typecheck, production build |
| Smoke / e2e | `apps/web/e2e` | Workspaces, Data Hub, Connections, Ontology, Intelligence, Entity Explorer, Data Operations, Investigations, Aion, Governance, Customization, design-token journeys |
| Public demonstration | `tests/test_public_demo.py`, `apps/web/e2e-demo`, `scripts/verify_public_demo.sh` | Refused operations, separate visitors, profile mixing, visitor journey, container check |

Tests use isolated temporary SQLite files. Migration and restore also run on PostgreSQL when `CORTEX_TEST_POSTGRES_URL` is set, as in CI. CI verifies Alembic upgrade/downgrade/upgrade.

## Not tested here

Live Azure blobs, Foundry, RetailSur serving, production identity, visual regression of every empty state.
