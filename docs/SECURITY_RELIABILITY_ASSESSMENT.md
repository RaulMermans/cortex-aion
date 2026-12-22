# Security and reliability assessment (Sprint 12A)

Reviewed on 2026-12-22 against `main` at `638f808`. Based on code review, local execution and containers. Nothing in Azure was inspected or changed.

P0: security, data loss or release-blocking. P1: significant reliability or operational weakness. P2: noncritical.

## P0

| Finding | Status |
|---|---|
| Writes were confirmed to the caller before they were committed, so a failed commit looked like success | Fixed: commit happens before the response |
| Deployed state is lost whenever the container is replaced | Software fixed (ADR-018). **Still true in Azure until the operator activates it** |
| Critical advisory in the web framework, plus two high ones in its dependencies | Fixed: Next.js 15.5.31, with `postcss` and `sharp` overridden to patched versions |

## P1

| Area | Finding | Status |
|---|---|---|
| Configuration | A mistyped environment name was treated as development; invalid configuration still started | Fixed: fails closed |
| Local API | Any website open in the browser could send writes to the local API | Fixed: origin check |
| Agent | The web proxy dropped answers after 30 seconds, while a turn may take 120 | Fixed |
| Agent | Double submission could run a paid turn twice; a crash blocked the conversation for good | Fixed: unique keys, resend returns the stored turn, interrupted turns are closed |
| Agent | After a timeout or a failed tool call, every later turn in the conversation failed too | Fixed: failure is returned to the agent, or the native conversation restarts |
| Governance | Two simultaneous decisions on one proposal could both succeed; blocked executions left no audit record | Fixed |
| Integrations | Raw provider messages could reach users, including endpoints | Fixed: normalized errors |
| Integrations | Removing an operator approval did not revoke existing connections | Fixed: checked on every call |
| Integrations | Provider redirects would have carried the access token to another host; responses were unbounded | Fixed |
| Integrations | A metric query could start a stopped SQL warehouse | Fixed: state is checked first |
| Intelligence | Any metric backed by a connection crashed; an unusable provider result was shown as "no records" | Fixed: reported as unavailable |
| Data Hub | A temporary storage outage marked datasets as missing permanently; the table cache was unbounded | Fixed |
| Operations | No request ids, structured logs, readiness or daily agent limit | Fixed |

## Remaining

| Priority | Limitation |
|---|---|
| P1 | The internal API trusts every caller inside its Container Apps environment. Acceptable only while a single owner uses it and nothing else runs there |
| P1 | One identity: the person who proposes an action also approves it. Approval is a record, not separation of duties |
| P1 | Rate and concurrency limits are per process |
| P2 | Data Factory bindings authorize the factory name but filter runs by pipeline name, so live runs never appear (12B) |
| P2 | Databricks query results are not yet mapped to metric values, so live metrics report unavailable; its SQL parameters are unverified live (12B) |
| P2 | The gateway accepts a request without an identity-provider header, relying on GitHub being the only provider configured |
| P2 | The proposal list loads all rows |
| P2 | Workflow actions are pinned by version tag, not by commit |

## Supply chain and secrets

- Python dependencies: no known vulnerabilities (`pip-audit`). Web dependencies: none (`npm audit`).
- Full Git history (84 commits): no secrets. Two false positives, pipeline run keys in fixtures, are listed in `.gitleaksignore`.
- The `security` workflow repeats both checks on pull requests and weekly. It is separate from `ci`, so a new advisory cannot block an urgent deployment.
