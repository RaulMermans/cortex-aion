# Foundry agent configuration

Microsoft Foundry remains the authoring and execution environment. This directory records sanitized snapshots of the portal-authored agent for review and reproducibility.

- [aion.v2.yaml](aion.v2.yaml): active version 2 as exported from the playground on 2026-12-13. Behavioral instructions, model deployment alias and parameters are preserved. Identity GUIDs, service metadata, timestamps and other environment-specific fields are deliberately excluded.
- This is a snapshot, not an automatic synchronization mechanism or a directly deployable ARM template. The SDK bridge does not read it; the live named agent remains authoritative.
- To update: save and test the agent in Foundry, export its YAML, review and remove environment-specific identity/connection details, then commit a new versioned snapshot via PR.
- Never commit keys, tokens, private data, subscription or identity IDs. Keep the actual project endpoint and agent name in backend environment configuration.
- Do not publish/redeploy the agent from Git until a reviewed deployment workflow exists. See [runtime handoff](../../docs/integrations/FOUNDRY_AGENT_HANDOFF.md).
- Tools are empty in v2. Register [tools.readonly.json](tools.readonly.json) in the portal, or set `CORTEX_FOUNDRY_INLINE_TOOLS=1`. Do not publish a new version from Git.

## Read-only runtime smoke check

Run in an authenticated Azure Cloud Shell Bash session, with the repository checked out and Python requirements installed. Export the project endpoint from the portal, the existing agent name, `CORTEX_AUTH=cli` and `CORTEX_FOUNDRY_ENABLED=1`. Then run `python -m scripts.smoke_foundry` from the repository root. This invokes the repository's actual provider with a fixed, non-sensitive message; it does not deploy infrastructure, launch a server, or access business data. A successful response consumes model tokens and may persist a native Foundry conversation. This is not a full application or tool-execution acceptance test.
