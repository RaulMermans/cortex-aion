# Sprint 09 — Aion Agent Experience

## Objective

Conversation UX with an explicit simulated provider; Foundry contract unchanged.

## Scope

Chat UI, workspace context assembly, simulated `AgentProvider` labelled as simulation. Live Foundry still optional/unconfigured.

## Dependencies

Sprint 08 evidence model, AgentProvider from Sprint 01.

## Tasks

Simulated deterministic replies; no LangChain; no paid APIs in default CI.

## Deliverables

Agent module, eval stubs, tests.

## Acceptance

UI never claims Foundry connectivity in simulation; live provider remains 503/unavailable without config.

## Exclusions

Production agent instructions, model hosting, RAG databases.
