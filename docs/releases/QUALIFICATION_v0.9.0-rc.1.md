# Qualification of 0.9.0-rc.1

Reviewed on 2026-12-22 against `main` at `6de4192`. Based on code review, the running application, containers and automated tests. Nothing in Azure was contacted.

## Gates

| Gate | State |
|---|---|
| A. Software release candidate | Met offline; the CI result is recorded in the pull request |
| B. Private Azure acceptance | Pending operator, checks 1 to 15 |
| C. Public demonstration acceptance | Pending operator, checks 16 and 17 |

**Conclusion: release-candidate-ready. Not 1.0.**

## Findings

P0: security, data loss, privacy or release-blocking. P1: important functionality, reliability or usability. P2: noncritical.

### P0, fixed

| Area | Finding |
|---|---|
| Gateway | A request body without a stated length was passed on in a way that let it hide a second request. In the public demonstration one visitor could act inside another visitor's session. The gateway on `main` has the same flaw, where only the signed-in owner gets far enough to use it. Such requests are now refused, and clients no longer share connections |

It was found by an independent review of the new public profile before release, reproduced against the old gateway and shown to fail against the new one. The container workflow now checks it for both profiles.

### P1, fixed

| Area | Finding |
|---|---|
| Agent | Aion saw the titles of an investigation's evidence but not the values |
| Evidence | A stored series kept its first 40 points. For a longer period the chart ended early, and the agent would have taken old values for the latest |
| Truthfulness | Several screens, and the context sent to the agent, always said Foundry was not configured |
| Delivery | A leaked secret or vulnerable dependency did not stop a deployment |
| Accessibility | Dialogs did not hold or return focus. Table rows could not be opened with the keyboard. Hidden mobile navigation could still receive focus |
| Navigation | Header and menu scrolled away. Some links led to disabled areas |
| Public demonstration | Identical calculations for every visitor made 16 simultaneous readers wait up to 14 seconds. Unchanged visitors now share the answer: 17 ms on half a CPU |
| Public demonstration | Four stalled requests could block it for everyone. Bodies are now read before a request takes a place, within 15 seconds |
| Public demonstration | One address could take every place for changes in a second. An address now gets at most five |

### P2, fixed

Contrast in both themes, unlabelled controls, overlapping ontology labels, hidden approval status on phones, cramped evidence view beside the Aion panel, a local port in error messages.

### Open

| Priority | Limitation |
|---|---|
| P1 | The internal API trusts every caller inside its environment. Acceptable for one owner with nothing else running there |
| P1 | One identity proposes and approves |
| P1 | Durable state in Azure has not been observed. Until PostgreSQL is active, state is lost when the container is replaced |
| P2 | Limits are per process, so one replica per app |
| P2 | Several addresses together can still fill the demonstration's places for changes, or use up its request limit |
| P2 | Report outlines stay in the browser. Not moved to the server: the export is the lasting copy |
| P2 | Base images are not scanned, and workflow actions are pinned by version tag |
| P2 | The gateway accepts a request without an identity-provider header, relying on GitHub being the only provider |

## Threat model

| Who | Could try | Control | What remains |
|---|---|---|---|
| Anonymous visitor to the private address | Open pages or the API | Azure sign-in, then one permitted account, then an API without public ingress | Depends on the operator keeping sign-in and ingress as configured |
| Another website | Make the owner's browser send a change | Exact origin check on every change | |
| Anonymous visitor to the demonstration | Reach private data, other visitors or paid services | Separate environment with no identity; listed operations only; one private copy each | Slowing the demonstration down |
| Text inside data or notes | Instruct the agent | Data is marked as untrusted; read-only tools; notes and records withheld; no approval tool | A misleading answer, which citations help to spot |
| Someone with code access | Leak a secret or add a vulnerable package | Scans inside CI, OIDC without stored cloud keys, deployment only from current `main` | Review of workflow changes |
| Another workload in the private environment | Call the API as the owner | None in the software | Run nothing else there |

This is not multi-tenant security.

## Statistics and consistency

- One automated check follows a figure through the dashboard, Intelligence, Aion's context, a report and stored evidence, and requires the same value everywhere.
- Known-value checks cover comparisons, missing days, a zero earlier value, minimum sample sizes, currency mixing and correlation. Rules: `docs/STATISTICAL_METHODS.md`.

## Persistence

| Check | Result |
|---|---|
| All migrations on SQLite and PostgreSQL 16 | Passed |
| Container replaced, conversation and dataset kept | Passed |
| Backup, verification and restore | Passed |
| Database stopped: alive, not ready, clear message, recovers | Passed |
| Database from the previous release opened by this one, and back | Passed; views and investigations kept |
| Durable state in Azure | **Not observed** |

## Performance and cost

Measured on local containers, demonstration API limited to half a CPU and 1 GB.

| Measure | Result |
|---|---|
| Start until healthy | 5 seconds |
| Dashboard, first calculation | about 1 second |
| Dashboard, repeated | 2 to 3 ms |
| 16 simultaneous readers | 95% within 17 ms |
| Memory | 111 MB API, 90 MB gateway and web |

Opening a page never calls Foundry or starts compute. Agent turns stay limited to 200 a day, and answers from connected sources are reused for two minutes. The demonstration cannot call a paid service, and two single-replica apps are its maximum.

## Accessibility and browsers

- Automated rules (axe-core, WCAG 2.1 A and AA) on 16 private and 9 public pages, dark and light, 1440 and 390 pixels wide. Contrast, link, scrolling and landmark findings were fixed. One rule still reports labels that contain more than the visible text, such as "Open command palette" beside a shortcut; reviewed and kept.
- Keyboard: dialogs, tables, navigation, Aion panel. Animations stop when reduced motion is requested. Every chart has a table.
- Chromium only. No screen reader, Firefox or Safari. This is not a certification.

## Evidence

`evidence/sprint-12d/` has the screenshots, all with synthetic data. The diagram is `docs/architecture/overview.light.svg`. The acceptance matrix is `docs/integrations/LIVE_ACCEPTANCE_MATRIX.md`.
