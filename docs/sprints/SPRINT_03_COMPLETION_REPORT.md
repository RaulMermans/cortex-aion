# Sprint 03 completion report

Status: **complete**. Remote GitHub Actions inspected on head `99edb59`: **success**.

## 1. Executive summary

Sprint 03 replaces the planned Data Hub empty state with a workspace-scoped dataset catalog. Operators can register sources, onboard bounded CSV/JSON/Parquet files, inspect schema and profiles, preview records, version datasets, define structural contracts, and register Azure Data Lake or Databricks references without claiming connectivity. RetailSur historical descriptors and Horizon Hospitality synthetic fixtures share the same generic components. NYC 311 is not a Data Hub dependency.

## 2. Baseline repository state

- Fetched `origin/main`. Local `main` fast-forwarded from `83313ba` to merge `e076574` (PR #3).
- Final Sprint 02 head: `34aefa3`. Inspected remote CI run cited in the brief: `48893090678`.
- Working tree at audit: clean.
- Branch: `cursor/sprint-03-data-hub-97a1`.
- Pull request: [#4](https://github.com/RaulMermans/cortex-aion/pull/4) (open, mergeable).

## 3. Implemented capabilities

- Persistent DataSource, Dataset, DatasetVersion, DatasetColumn, DataProfile, DataContract records.
- Bounded local storage (`CORTEX_DATA_STORAGE_PATH`).
- CSV (UTF-8; comma, semicolon or tab), tabular JSON, Parquet onboarding with limits.
- Schema inspection, exact profiling, typed preview (search, sort, filters, pagination).
- Immutable versions and schema diff.
- Structural contracts and validation.
- External references: registered, not connected; no fabricated rows or profiles.
- RetailSur six source descriptors plus documented lakehouse table references.
- Horizon synthetic relational fixtures plus an imperfect quality fixture.

## 4. Database and migration decisions

Alembic revision `0002_data_hub` extends `0001_workspace_engine` without dropping workspaces. Tests upgrade a Sprint 02 schema and confirm existing workspace rows and preferences survive.

## 5. Dataset storage architecture

SQLite holds metadata only (ADR-008). Files are stored under application-generated UUIDs. API storage references are `local://{id}`. Failed writes delete partial files. Missing files mark the version `missing_local_file` and do not fall back to another dataset.

Limits (development defaults): 25 MB upload, 100k rows, 200 columns, 100-row preview page, 4096-character cells, JSON depth 4, 512 MB storage quota.

## 6. Provider contracts

`local_file`, `synthetic_fixture`, and `external_reference` implementations share the Data Hub API. NYC 311 remains the legacy investigation provider. No silent live→demo fallback.

## 7. Onboarding architecture

Synchronous multipart import: validate → fingerprint → persist file → persist version. Policy acknowledgement is required. Nested JSON is rejected. Empty datasets are rejected.

## 8. Profiling methodology

Exact full-table statistics for accessible local versions. Null percentages use row count as the denominator. Duplicate rows are exact tuple matches, not business errors. Common values are suppressed for potential identifiers and confidential/restricted classifications. External versions return `unavailable` profiles.

## 9. Data contract semantics

Rules: required column, expected type, non-null, unique, numeric range, allowed values. Results: pass, fail, or not_evaluated. Original data is never rewritten.

## 10. Versioning architecture

Monotonic version numbers. Previous versions remain readable. Current version is explicit. Schema comparison reports added, removed and type-changed columns.

## 11. RetailSur descriptor inventory

Raw: `ventas_2026_10.csv`, `productos.json`, `tiendas.csv`, `clientes_crm.csv`, `clientes_erp.csv`, `correspondencia_clientes.csv`. Documented Databricks tables include bronze/silver/gold names from the notebook. No original files, no live row counts, no financial KPIs in the UI.

## 12. Horizon Hospitality fixture inventory

Guests (24), properties (6), bookings (40), services (8), service transactions (30), quality-issues (12, intentional defects). Generator: `app/datasets/horizon.py`. Currency EUR except the imperfect fixture.

## 13. Workspace isolation review

Cross-workspace IDs return 404. Viewers cannot import. Archived workspaces cannot mutate. Isolation is local-development grade, not production multi-tenancy.

## 14. Security and data policy review

No secrets in Git. Dataset files gitignored. External configs reject URLs and secret keys. Preview is not SQL. Uploads are not statically served.

## 15. Actual commands executed

```text
git fetch origin main && git pull origin main
python3 -m pytest -q                          # 53 passed
cd apps/web && npm run lint                   # exit 0
cd apps/web && npm run typecheck              # exit 0
cd apps/web && npm run build                  # Next.js 15.5.9, exit 0
cd apps/web && CI=true npx playwright test    # 16 passed
python3 scripts/export_openapi.py
```

## 16. Backend test results

`53 passed` (`evidence/sprint-03/pytest.txt`). NYC 311 and Sprint 02 workspace tests retained.

## 17. Frontend verification results

Lint, typecheck and production build passed (`evidence/sprint-03/frontend-build.txt`).

## 18. Playwright results

`16 passed` (`evidence/sprint-03/e2e.txt`): prior workspace smoke plus Data Hub catalog, Horizon inspect, upload/version/contract/archive, workspace isolation, Databricks descriptor, backend unavailable.

## 19. Screenshots

- `evidence/sprint-03/ui-retailsur-data-hub.png`
- `evidence/sprint-03/ui-horizon-dataset.png`

## 20. Mocked versus live capability matrix

See `docs/MOCKED_VS_LIVE.md`. Local Data Hub is available. Azure dataset access is registered, not connected.

## 21. Known limitations

- No live Azure or Databricks connectivity.
- Preview page size is capped (default 10 in the UI, max 100).
- Contracts UI is a minimal rule form, not a visual builder.
- Local identity is not Entra ID.
- DuckDB was not introduced; preview uses in-process filtering.

## 22. Definition of Done checklist

| Criterion | Result |
|---|---|
| Sprint 02 baseline audited | Yes |
| Existing workspaces survive migration | Yes |
| Dataset metadata persistent | Yes |
| Workspace-scoped resources + authz | Yes |
| CSV / JSON / Parquet onboarding | Yes |
| Upload limits enforced | Yes |
| Local files outside Git | Yes |
| Schema, profile, preview | Yes |
| Versions + schema diff | Yes |
| Contracts | Yes |
| Explicit provenance | Yes |
| External refs not connected | Yes |
| RetailSur descriptors without original files | Yes |
| Horizon synthetic datasets | Yes |
| Same Data Hub across domains | Yes |
| Module registry implemented | Yes |
| NYC 311 legacy preserved | Yes |
| Foundry out of sprint | Yes |
| Backend, frontend, Playwright | Yes |
| Docs match implementation | Yes |
| Remote CI | **success** on `99edb59`: PR run [48948581991](https://github.com/RaulMermans/cortex-aion/actions/runs/48948581991) and push run [48948573533](https://github.com/RaulMermans/cortex-aion/actions/runs/48948573533). Jobs backend, frontend, smoke (Alembic, pytest, lint, typecheck, build, Playwright). Inspected 12 Dec 2026, 08:47 Europe/Madrid. |

## 23. Sprint 04 readiness

Stable identifiers exist for workspace, dataset, version and column. Do not start the ontology engine in this change set.
