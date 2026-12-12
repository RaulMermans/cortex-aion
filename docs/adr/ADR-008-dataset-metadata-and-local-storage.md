# ADR-008: Dataset metadata persistence, bounded local storage and future Azure-backed access

- Status: Accepted
- Date: 2026-12-12
- Relates to: ADR-006, ADR-007

## Context

Sprint 03 must catalog datasets, onboard bounded local files and register Azure references without turning SQLite into a warehouse or claiming live Azure connectivity.

## Decision

1. **SQLite stores metadata only**: sources, datasets, versions, columns, profiles, contracts and provenance. Uploaded records are not stored as SQL rows.
2. **Bounded local files** live under `CORTEX_DATA_STORAGE_PATH` (default `data/dataset-files/`), using application-generated identifiers. User filenames are metadata. Absolute paths are not exposed. SHA-256 fingerprints are stored on versions.
3. **Azure remains the enterprise store**. External Data Lake and Databricks descriptors are typed, secret-free and explicitly `registered_not_connected`. Preview, profile and row counts are not fabricated.
4. **Providers** (`local_file`, `synthetic_fixture`, `external_reference`) share the same API and UI. There is no silent fallback from external to synthetic records.
5. **NYC 311** stays a legacy investigation provider and is not a Data Hub source.

## Alternatives

- Store tabular rows in SQLite — rejected (second warehouse).
- Fetch Azure during onboarding — rejected (credentials, paid APIs, false connectivity).
- DuckDB server process — rejected for Sprint 03; PyArrow + in-process filtering is sufficient for bounded files.

## Consequences

Git ignores dataset files. Docker Compose persists them on the existing `data/` volume. Ontology (Sprint 04) can bind to stable dataset, version and column identifiers.
