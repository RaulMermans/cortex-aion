# Sprint 09B completion report

Live Foundry **business tool** integration. Software implementation is **integration-ready**. Full sprint acceptance is **pending** an operator-verified tool-backed Foundry turn.

## Baseline and repository state

- Remote `main` at start: `d321cc6771b7dffb239cbc710e38ec1ef0243195`.
- Migration `0009_agent_tool_transport` (citations, evidence JSON, native response ref).
- Branch: `cursor/feat-sprint-09b-foundry-business-tools-46d6`.

## Native tool-call architecture

`FoundryAgentProvider` keeps the existing Azure AI Projects 2.x agent-scoped OpenAI client. When `CORTEX_FOUNDRY_TOOLS_ENABLED=1`, function-call items are executed through `ToolDispatcher` and returned as `function_call_output` with the original `call_id`, then the Responses request continues (`previous_response_id` + conversation). Foundry still chooses tools. The application does not plan.

Tool definitions are generated from `TOOL_CATALOG` (`azure/foundry/tools.readonly.json`, `python -m scripts.export_foundry_tools`). Aion v2 is not published from Git. Default live toolset is the representative core set; `CORTEX_FOUNDRY_TOOLSET=all` enables the full read-only inventory. Optional `CORTEX_FOUNDRY_INLINE_TOOLS=1` attaches definitions on the request without mutating the portal agent.

## Context and evidence

Turns send bounded developer context (control, workspace, semantic summaries, labelled untrusted data). Citations in assistant text must match `[cite:ID]` against evidence retrieved in that turn. Invented references are omitted. Dataset version requests fail explicitly; the current version is not substituted.

## Security corrections

- `/agent/tools/execute` is forbidden when `CORTEX_ENV` is production-like (`production`, `prod`, `cloud`, `container`).
- `CORTEX_AGENT_HARNESS` is ignored in those environments.
- Tool input/output size, item counts and turn budgets are enforced.
- Conversations and messages are page-bounded.
- Unavailable or rejected tool outcomes are not stored as successful results.
- Merging to `main` does not enable live tool execution until `CORTEX_FOUNDRY_TOOLS_ENABLED` is set on the API.

## UX/UI

Agent workspace and contextual panel were reduced: typography-first conversation, collapsed execution timeline, verified citation chips, compact panel, resizable inspector, no persistent Foundry banner. Shared `PageHeader` and `EmptyState` cover Agent surfaces only.

## Tests (local)

| Check | Result |
|---|---|
| `python -m pytest -q` | 91 passed |
| Playwright | 29 passed |
| lint, typecheck, production build | passed |

Live Foundry evaluations were **not** run (no project credentials in this environment).

## Operator handoff

See `docs/integrations/FOUNDRY_AGENT_HANDOFF.md`. Register generated function tools on the portal agent (or enable inline tools), set `CORTEX_FOUNDRY_TOOLS_ENABLED=1`, then run `python -m scripts.eval_foundry_agent` or the Horizon booking / RetailSur coverage scenarios in the application.

## Known limitations

- Streaming is not implemented.
- Portal agent version pinning and Git-to-Foundry sync do not exist.
- Azure Databricks / ADLS / ADF live reads are Sprint 09C.
- Automatic deployment may roll API images after merge; keep tools gated until verified.

## Sprint 09C readiness

Agent tools already call Intelligence, Datasets, Operations and Investigations. Connecting Databricks SQL should not require new tool names.
