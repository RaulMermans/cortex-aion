# Scratchpad

## Current sprint
Sprint 09B — first Foundry runtime bridge; partial, live application acceptance pending.

## Decisions
- Existing prompt agent is authored in Foundry. No parallel runtime or silent fallback.
- Explicit process configuration; default local development is offline.
- Native conversation reference is persisted per owner-private conversation.
- Initial handshake sends user text only; do not send sensitive data. Business context and read-only function transport are next.

## Portal agent snapshot
- Active v2 definition captured under `azure/foundry/`, sanitized. Portal remains authoritative; no automatic synchronization yet.
- Optional operator-run provider smoke check: `python -m scripts.smoke_foundry`.

## Remaining
- Verify CI and run a real application turn with authorized Azure credentials.
- Register read-only tools and connect bounded workspace context, evidence, and function-call lifecycle.
- Reconcile provider readiness surfaces, version synchronization, production identity, consumption controls, streaming and evaluations.
- Cloud hosting and GitHub deployment automation remain separate.

## Blockers
Azure identity/endpoint configuration and live application acceptance require the operator environment.
