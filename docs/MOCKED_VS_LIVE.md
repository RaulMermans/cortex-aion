# Mocked vs live

| Capability | State | Provenance | Where |
|---|---|---|---|
| NYC 311 investigation (default) | available | synthetic_demo | `CORTEX_MODE=demo` |
| NYC 311 investigation (Azure) | available when configured | live_azure | explicit env; 503 on failure |
| Legacy review HTML | available | same as API | `/legacy` |
| OS shell / navigation | available | n/a | `apps/web` |
| Health / status / capabilities | available | n/a | `/api/v1/*` |
| RetailSur lakehouse | historical | historical_documented | docs + Databricks notebook |
| RetailSur in the app | unavailable | planned | empty workspace note |
| Aion Agent chat | unavailable | planned | AgentProvider stub |
| Foundry connectivity | unavailable | not_configured | no HTTP client |
| Workspace persistence | unavailable | planned | Sprint 02 |
| Ontology / BI / CRM editors | unavailable | planned | empty routes |
| ADF / Databricks execution | external | Track A | not started by this app |

Silent fallback from Azure to demo is a **defect**.
