# Security

## Deployment boundary (Sprint 12A)

There is exactly one user. Azure Easy Auth signs in, the web gateway admits one principal id, and the internal API acts as one configured identity.

- The API does not authenticate its caller. It relies on internal ingress: any workload inside the same Container Apps environment can call it as the owner. Run nothing untrusted there. Identity headers sent to the API are ignored.
- Real multi-user access needs verified per-user tokens at the API, mapped to memberships. That does not exist, and this is not production-grade identity.
- The gateway enforces the origin of writes when deployed. In local development the API does it.
- Unsafe or contradictory settings stop startup. Messages name variables, never values.
- Request bodies, uploads, provider responses and expensive operations are bounded (`docs/OPERATIONS.md`).
- Logs carry identifiers, outcomes and durations. Exception messages, query strings, conversation text and record values are not logged.

Full findings: `docs/SECURITY_RELIABILITY_ASSESSMENT.md`.

## Public demonstration boundary (Sprint 12D)

- A separate profile in a separate environment, with synthetic data only (ADR-019). It cannot start with private settings, a managed identity or an enabled live feature.
- The API refuses every operation that is not on the list in `app/public_demo.py`, including legacy routes and documentation. Hidden buttons are never the control.
- Each visitor's changes go to a private copy. The shared database is opened read-only.
- Both gateway profiles refuse a request body without a stated length, so it cannot hide a second request.
- The public gateway admits a list of paths, forwards only the demonstration cookie, and serves nothing from an API that does not report the public profile.

Sprint 02 is a local developer workspace with a **server-controlled local identity**. Do not expose it on a public network. This is not production multi-tenant security.

## Current controls

- Local identity comes from process configuration (`CORTEX_LOCAL_IDENTITY_ID`), never from an untrusted request header or body.
- Workspace membership and roles (`owner` / `editor` / `viewer`) are enforced in the API. Frontend hiding is not sufficient.
- Archived workspaces cannot be selected or mutated until restored.
- Azure access via Entra only; no keys or SAS in code. Workspace settings must not store secrets.
- Investigation errors log exception type only; response body is generic 503.
- Frontend holds no cloud credentials. `NEXT_PUBLIC_*` is limited to the API base URL.
- `.env` is gitignored. Application SQLite files are gitignored.
- Default native services bind to `127.0.0.1`. Compose publishes ports on localhost.

## Threat notes

| Risk | Mitigation now | Later |
|---|---|---|
| Secret commit | gitignore, public-repo review, history scan in the `security` workflow | push protection |
| Demo mistaken for live | provenance in API and UI | workspace policy |
| SSRF via storage account | account name charset check; path prefix `nyc311/` | allowlists |
| Workspace cross-talk | server-side membership + workspace IDs | Entra / real tenancy |
| Agent prompt injection | untrusted source text isolated from control metadata; the agent has read-only tools and cannot approve; notes and records are withheld from investigation evidence | evaluation against live answers |
| Unauthenticated public bind | localhost default | reverse proxy + Entra |

## Data Hub controls (Sprint 03)

- Workspace membership is required for every dataset, source, preview and profile call. IDs from another workspace return 404, not another business’s data.
- Viewers may inspect; editors/owners register, version, archive and validate.
- Uploads are size-bounded (default 25 MB), row/column bounded, UTF-8 CSV/JSON or Parquet. Nested JSON is rejected. Paths are application-generated; traversal and symlinks are rejected.
- External descriptors reject URLs, SAS tokens and secret keys. The app does not fetch user-supplied HTTP locations.
- Preview filters are typed operators, never SQL.
- Logs and API errors must not include storage paths or file contents.

## Ontology controls (Sprint 04)

- Ontology resources are workspace-scoped. Entity, dataset, version and column IDs from another workspace return 404.
- Viewers may inspect; editors/owners mutate, validate and publish.
- Mappings cannot bind to another workspace's datasets. Metric definitions cannot execute code or SQL.

## Intelligence controls (Sprint 05)

- Analytical queries are workspace-scoped and resolve metrics only inside the selected published revision.
- Drill-down reuses Data Hub preview limits; scalar responses do not include raw enterprise rows.
- CSV export prefixes formula-like cells. Viewers cannot create or delete saved views.
- No arbitrary SQL or user expressions. Local execution is row-bounded.
- Published revisions are snapshots; later draft edits do not rewrite them.
- User-authored names and descriptions in the semantic context contract are untrusted data, not system instructions.

## Entity explorer controls (Sprint 06)

- Entity and related-record queries are workspace-scoped and resolve only inside the selected published revision.
- Record identities are confirmed ontology identities, not client-invented keys. Related navigation cannot cross workspaces.
- Saved segments store filters and property ids, not copies of enterprise rows. Viewers cannot create or delete segments.
- Object search is bounded and uses mapped identity/display properties only.
- Agent context is assembled server-side; browser-supplied workspace or record references are not trusted as authorization.
- Local authorization is not production multi-tenant security.

## Operations controls (Sprint 07)

- Pipeline, run, observation, freshness and alert resources are workspace-scoped.
- Lineage cannot include nodes from another workspace.
- Viewers inspect; editors/owners register pipeline metadata, set freshness policies and acknowledge alerts.
- External pipeline references reject URLs, tokens and secret-like keys. The app does not execute them.
- Operational metadata does not copy raw enterprise rows. Historical quarantine counts keep source references.
- Agent operations context omits raw records. Author and system descriptions are untrusted.

Local development still has no production authentication.

## Investigation controls (Sprint 08)

- Investigations, evidence, hypotheses, findings, decisions and follow-ups are workspace-scoped.
- Evidence IDs cannot be borrowed from another investigation or workspace.
- System evidence is resolved server-side; client-supplied metric values are ignored.
- Historical snapshots do not bypass current membership checks when opening source resources.
- Manual notes are untrusted user text. There is no arbitrary URL fetch.
- Viewers inspect; editors/owners mutate. Snapshots are size-bounded and omit raw enterprise exports.

## Agent controls (Sprint 09A / 09B)

- Conversations are private to the creating local identity. Workspace membership does not expose others' transcripts.
- Context references are resolved on the server. Tool arguments cannot grant extra authority or select another workspace or identity.
- Direct `POST .../agent/tools/execute` is disabled in production-like environments. Production dispatch is the Foundry turn callback.
- `CORTEX_AGENT_HARNESS` stops startup unless `CORTEX_ENV` is local, development, dev or test.
- Tool input/output size, result counts and per-turn Foundry budgets are enforced. Missing dataset versions fail explicitly.
- Execution events store sanitized metadata only. Credentials must not appear in transcripts.
- Assistant citations are verified against evidence retrieved in that turn.
- This is not production-grade agent security.

## Integration controls (Sprint 09C)

- Workspace connections are membership-scoped. Cross-workspace connection and asset ids return 404.
- Bindings are operator-approved ids. The UI cannot submit arbitrary hosts, URLs or credentials.
- Registry rows store non-secret configuration references only.
- Capabilities and authorized resource prefixes are enforced on every adapter call. Disablement blocks new operations; audit remains.
- Agent access is explicit. Published metrics still require ontology mappings, tool authorization and budgets.
- `CORTEX_LIVE_INTEGRATIONS` defaults off. CI must not enable it.
- Adapter errors are normalized (auth denied, not found, timeout, compute unavailable). No silent synthetic fallback.

## Governance controls (Sprint 10)

- Proposals are workspace-scoped. Cross-workspace ids return 404. Client-supplied origin, approval status and agent claims are not trusted.
- The action registry is a closed set. There is no arbitrary command, SQL or HTTP execution interface.
- Policy is deny-by-default. External execution is globally restricted. Approval does not start Azure resources.
- Approval binds to the submitted payload hash and revision. Duplicate decisions and payload edits after submit are rejected.
- One local execute path exists: investigation follow-up, after approval, through existing investigation services.
- Audit events omit credentials, tokens and provider secrets.
- Local identity is still process-configured. This is not production-grade multi-user authorization.
- No flag enables production Azure mutation from this application.

## Customization controls (Sprint 11A)

- Configuration patches are schema-validated. Unknown modules, widget types, injected routes and components are rejected.
- Mandatory modules cannot be removed. Module visibility is not an authorization mechanism.
- Template application requires confirmation and cannot publish ontology, create datasets, provision cloud resources or change operator bindings.
- Dashboard widgets execute only through existing workspace services. Unavailable data is not replaced with zeros.
- Integration Hub never returns secrets. Live provider flags and Sprint 10 approval rules stay in force.
- Local identity remains process-configured. This is not production-grade multi-user authorization.

## Workspace isolation

Implemented for local development only. Isolation tests prove configuration and authorization boundaries in-process. They do **not** establish production-grade multi-tenant security.
