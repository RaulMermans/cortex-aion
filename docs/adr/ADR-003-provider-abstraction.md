# ADR-003: Data and agent provider abstraction

- Status: Accepted
- Date: 2026-12-11

## Context

The UI must not import Azure SDKs. Future Databricks SQL and Foundry HTTP should plug in without rewriting pages.

## Decision

Minimal Protocol-based providers in `app/providers/`:

- `DataProvider` — batch load + capability descriptors.
- `AgentProvider` — availability + message contract; Sprint 01 implementation raises/returns not_configured.

Registration is explicit from `CORTEX_MODE`.

## Alternatives

- Per-page Azure clients — rejected (coupling).
- Generic plugin marketplace — premature.

## Consequences

NYC 311 continues to use `app/source.py`. New sources add providers, not frontend forks.
