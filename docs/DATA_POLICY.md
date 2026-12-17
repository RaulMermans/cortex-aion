# Data policy

The GitHub repository is public.

## Allowed in Git and the local app

- Synthetic demo rows (`DEMO-*` keys) in `app/source.py`.
- Public NYC 311 **schema** and investigation **rules**.
- Documented **aggregates** from academic runs (README, `docs/v0.1-validation.md`, RetailSur tables).
- ADF JSON and parameterized Databricks notebook **source** (no cell outputs, no original CSVs).

## Not allowed

- Original RetailSur files or customer-level records.
- Executed notebook outputs with environment identifiers.
- Access keys, tokens, private blob URLs with secrets.
- New invented “business results” presented as observed.

## Provenance labels

| Label | Meaning |
|---|---|
| `synthetic_demo` | Fixture generated in-process |
| `historical_documented` | Published academic aggregate |
| `live_azure` | Configured blob read in this process |
| `unavailable` | Provider not configured |
| `planned` | Roadmap only |

Screenshots and `evidence/` must be sanitized (no account names, no personal data). Horizon Hospitality is fictional; do not copy records from a real employer.

Local SQLite files are application state only and must not contain original academic datasets or customer records. Ontology metadata, saved analytical views, entity segments, investigation evidence and agent conversations store configuration, bounded summaries and mappings, never copied enterprise rows. Conversation logs must not contain credentials.

Local uploaded files under `CORTEX_DATA_STORAGE_PATH` are workspace-scoped application storage. Do not commit them. Uploading original RetailSur academic datasets is forbidden. Classification labels do not replace authorization. The application cannot determine legal authorization; operators must acknowledge the data policy.

Provenance also includes `authorized_local_upload` and `external_unverified`. `verified_live` is reserved for actually connected providers.

Connection audit stores actor, capability, outcome, duration and sanitized notes. It must not store query result rows, tokens or customer records. Synthetic discovery fixtures used in Sprint 09C are labelled `synthetic_demo`.
