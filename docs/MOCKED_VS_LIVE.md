# Mocked vs live

| Capability | State | Provenance | Where |
|---|---|---|---|
| Workspace engine | available | n/a | SQLite application state |
| RetailSur workspace | available (empty of live data) | historical_documented | seeded workspace; lakehouse not served |
| Horizon Hospitality | available (synthetic) | n/a | seeded demonstration workspace |
| NYC 311 investigation (default OS) | unavailable | planned / legacy | not a default workspace |
| NYC 311 investigation (legacy) | available | synthetic_demo | `/investigations/nyc311`, `/api/investigation` |
| NYC 311 investigation (Azure) | available when configured | live_azure | explicit env; 503 on failure |
| Legacy review HTML | available | same as API | `/legacy` |
| OS shell / navigation | available | n/a | `apps/web` `/w/{slug}` |
| Health / status / capabilities | available | n/a | `/api/v1/*` |
| RetailSur lakehouse | historical | historical_documented | docs + Databricks notebook |
| RetailSur in the app | unavailable | historical_evidence | Overview empty-state |
| Aion Agent chat | offline by default | opt-in Foundry bridge | text turns verified by operator; tools gated |
| Aion application foundation | available | n/a | Conversations, context, read-only tools |
| Foundry connectivity | opt-in, unverified until real turn | configured_unverified / verified_turn / tools_verified | last observed turn; not a health probe |
| Foundry business tools | gated | `CORTEX_FOUNDRY_TOOLS_ENABLED` | native function-call continuation; live tool acceptance pending |
| Data Hub (local catalog, upload, profile, contracts) | available | n/a / synthetic_demo / authorized_local_upload | `/w/{slug}/data/hub` |
| RetailSur source descriptors | available (metadata) | historical_documented | registered, not connected |
| Horizon synthetic datasets | available | synthetic_demo | seeded via generic onboarding |
| RetailSur Gold metrics | unavailable until enabled and published | live when read, otherwise unavailable or blocked | reader observed by the operator; published metrics pending live acceptance |
| Azure Data Lake / Databricks live read | unavailable until verified | external_unverified | adapters exist; `CORTEX_LIVE_INTEGRATIONS` off by default |
| Integration Control Plane | available (offline) | synthetic_demo / n/a | `/w/{slug}/data/connections`; live Azure pending |
| Ontology editor and graph | available | n/a / synthetic_demo / historical_documented | `/w/{slug}/data/ontology` |
| Horizon ontology | available (validated locally) | synthetic_demo | seeded via generic ontology service |
| RetailSur ontology | available (draft, unverified) | historical_documented | mappings registered, not connected |
| Metric execution / BI | available (local, bounded) | synthetic_demo / historical_documented | `/w/{slug}/intelligence`, `/overview` |
| Horizon published metrics | available | synthetic_demo | calculated from seeded fixtures |
| RetailSur published metrics | unavailable / definition-only | historical_documented | awaiting authorized Azure data |
| Entity Explorer | available (local, published revisions) | synthetic_demo / historical_documented | `/w/{slug}/customers` |
| Horizon entity records | available | synthetic_demo | generic explorer over seeded fixtures |
| RetailSur entity records | unavailable | historical_documented | definitions listed; Azure not queried |
| CRM write-back | unavailable | planned | out of scope |
| Data Operations (pipelines, quality, lineage) | available | locally_observed / historical_documented / synthetic_demonstration | `/w/{slug}/data/pipelines`, `/w/{slug}/data/quality` |
| RetailSur historical lakehouse run | historical | historical_documented | Operations catalog; timestamps unknown |
| Horizon local onboarding run | available | locally_observed | seeded dataset versions |
| Horizon synthetic failed run | demo | synthetic_demonstration | labelled; not an incident |
| Public demonstration | available locally, not deployed | synthetic_demo | `CORTEX_PUBLIC_DEMO=1`; no agent runs, example replies are fixed and labelled |
| Live Azure ADF/Databricks/Monitor telemetry | unavailable until verified | unavailable | ADF runs observed on request through an authorized connection; live acceptance pending |
| ADF / Databricks execution | external | Track A | not started by this app |
| Workspace investigations | available | locally_observed / historical_documented / synthetic_demonstration | `/w/{slug}/investigations` |
| RetailSur coverage investigation | historical | historical_documented | seeded demonstration; not a RetailSur business decision |
| Horizon contract investigation | available | locally_observed | actual local validation of synthetic Quality Issues data |
| Investigation reports | available | n/a | Markdown/JSON from stored records; no LLM |
| Aion investigation tools | available (read-only dispatch) | not_configured | Existing investigation services; Foundry not connected |
| Development agent harness | demo | explicit `CORTEX_AGENT_HARNESS` | Labelled integration demonstration only; never a Foundry fallback |
| Action proposals / Approval Center | available | n/a | `/w/{slug}/approvals`, `/w/{slug}/automations` |
| Local investigation follow-up execution | available after approval | locally_observed / synthetic_demo | Application record only |
| Azure pipeline rerun | unavailable | blocked / external_verification_required | Dry-run and approval records; app does not start ADF |
| Workspace customization / templates | available | n/a | Settings, onboarding, configuration version 2 |
| Overview dashboard widgets | available | synthetic_demo / historical_documented / locally_observed | Unavailable sources render as unavailable, not zero |
| Integration Hub | available (offline) | observed connection state | `/w/{slug}/data/connections`; live Azure pending operator verification |

Silent fallback from Azure to demo is a **defect**. Failed workspace requests must not substitute another workspace.
